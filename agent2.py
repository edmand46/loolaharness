"""loolaharness v2 — benchmark baseline agent.

Two mechanisms on top of the v1 bash-only loop:
  * dynamic tool/skill loading — only a short catalog sits in the system prompt;
    full JSON schemas are exposed after `load_tools(names=[...])`.
  * context compaction — old tool results are elided for free; if the request is
    still too big, older turns are summarized by the model itself.

Both are switchable for A/B runs: --tools static|dynamic, --compaction on|off.
Token usage is read from the API `usage` field and every run writes a JSONL trace.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"
load_dotenv(ENV_FILE)

SKIP_DIRS = {
    ".git", ".venv", "__pycache__", "node_modules", "traces",
    "dist", "build", ".mypy_cache", ".pytest_cache",
}
SUMMARY_MARKER = "[Context summary of earlier work]"
STATUS_MARKER = "[Status at last compaction]"

# Directories that never count as "the project" when hashing the working tree.
HASH_SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
                  ".mypy_cache", ".ruff_cache", "dist", "build", ".tox", ".eggs", "traces"}

COMPACT_SYSTEM_PROMPT = """\
You are compacting a coding-agent session so it can continue with less context.
If the conversation already contains an earlier summary (under "[Context summary
of earlier work]"), MERGE it with what happened since into ONE handover: keep
what is still relevant, add the new, drop only what is clearly obsolete.

Two sections, in this order.

1. **Critical facts** — copy these EXACTLY (numbers, formats, regexes, codes,
   names), because they cannot be recovered later from the files:
   - constants, limits, thresholds, magic values;
   - formats: strings, regexes, error messages, error codes, naming rules;
   - boundary and edge-case rules (what is allowed / rejected, ordering, ties);
   - rejected alternatives and WHY they were rejected;
   - errors hit and the workaround that fixed them;
   - agreements with the user (constraints on what may be changed).
   Anything else that lives in a file needs only a pointer: `path — section/line —
   what it covers`. Never invent; if a result was elided and you never saw it, say so.

2. **Progress** — one line per file touched: `path — what was done there`;
   the last command run and its outcome; the next concrete step.

No preamble, no restating the task, no copying config files. Dense bullet points."""

COMPACT_RETRY_SYSTEM_PROMPT = """\
You are compacting a coding-agent session so it can continue with less context.
Your previous summary was cut off by the output limit. Write it again, HARD CAP
250 words. Only: (1) critical facts that cannot be recovered from files — exact
values, formats, boundaries, rejected options + why, errors + fixes, user
constraints — as terse bullets; file paths for everything else; (2) one line per
touched file and the next step. No preamble, no task restatement, no prose."""


# --------------------------------------------------------------------------- config

@dataclass
class Config:
    base_url: str
    api_key: str
    model: str
    workdir: Path
    trace_dir: Path
    timeout: float = 120.0
    bash_timeout: int = 120
    max_turns: int = 200
    max_output_tokens: int = 8192
    max_truncation_prompts: int = 3
    context_window: int = 128000
    compact_at: float = 0.8
    keep_recent_ratio: float = 0.25
    compact_min_turns: int = 3
    max_final_test_runs: int = 3
    tools: str = "dynamic"
    compaction: str = "on"
    max_tool_output: int = 20000

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> "Config":
        workdir = Path(args.workdir or os.getcwd()).expanduser().resolve()
        trace_dir = Path(os.getenv("TRACE_DIR", str(ROOT / "traces"))).expanduser().resolve()
        return cls(
            base_url=os.getenv("LLM_BASE_URL", "").strip().rstrip("/"),
            api_key=os.getenv("LLM_API_KEY", "").strip(),
            model=os.getenv("LLM_MODEL", "").strip(),
            workdir=workdir,
            trace_dir=trace_dir,
            timeout=float(os.getenv("LLM_TIMEOUT", "120")),
            bash_timeout=int(os.getenv("BASH_TIMEOUT", "120")),
            max_turns=args.max_turns or int(os.getenv("MAX_TURNS", "200")),
            max_output_tokens=int(os.getenv("MAX_OUTPUT_TOKENS", "8192")),
            max_truncation_prompts=int(os.getenv("MAX_TRUNCATION_PROMPTS", "3")),
            context_window=args.context_window or int(os.getenv("CONTEXT_WINDOW", "128000")),
            compact_at=float(os.getenv("COMPACT_AT", "0.8")),
            keep_recent_ratio=float(os.getenv("KEEP_RECENT_RATIO", "0.25")),
            compact_min_turns=int(os.getenv("COMPACT_MIN_TURNS", "3")),
            max_final_test_runs=int(os.getenv("MAX_FINAL_TEST_RUNS", "3")),
            tools=(args.tools or os.getenv("AGENT_TOOLS", "dynamic")).lower(),
            compaction=(args.compaction or os.getenv("AGENT_COMPACTION", "on")).lower(),
            max_tool_output=int(os.getenv("MAX_TOOL_OUTPUT", "20000")),
        )

    def validate(self) -> None:
        values = {"LLM_BASE_URL": self.base_url, "LLM_API_KEY": self.api_key, "LLM_MODEL": self.model}
        missing = [name for name, value in values.items() if not value]
        if missing:
            sys.exit(f"Missing required config: {', '.join(missing)}\nFill them in: {ENV_FILE}")
        if self.tools not in ("static", "dynamic"):
            sys.exit(f"Invalid tools mode: {self.tools!r} (expected static|dynamic)")
        if self.compaction not in ("on", "off"):
            sys.exit(f"Invalid compaction mode: {self.compaction!r} (expected on|off)")
        if not self.workdir.is_dir():
            sys.exit(f"Workdir does not exist: {self.workdir}")


# ----------------------------------------------------------------------------- tools

@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[..., str]


def schema(tool: Tool) -> dict[str, Any]:
    return {"type": "function",
            "function": {"name": tool.name, "description": tool.description,
                         "parameters": tool.parameters}}


def obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required or [],
            "additionalProperties": False}


def s(description: str) -> dict[str, Any]:
    return {"type": "string", "description": description}


def i(description: str) -> dict[str, Any]:
    return {"type": "integer", "description": description}


def b(description: str) -> dict[str, Any]:
    return {"type": "boolean", "description": description}


def parse_skill(path: Path) -> tuple[str, str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    name = path.parent.name
    description = ""
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
    if m:
        frontmatter, body = m.groups()
        nm = re.search(r"^name:\s*(.+)$", frontmatter, re.M)
        if nm:
            name = nm.group(1).strip().strip("\"'")
        dm = re.search(r"^description:\s*(.+)$", frontmatter, re.M)
        if dm:
            description = dm.group(1).strip().strip("\"'")
    return name, description, body.strip()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clip_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    tail = max(0, limit - head - 60)
    return text[:head] + f"\n...[{len(text) - head - tail} chars clipped]...\n" + text[-tail:]


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def estimate_messages(messages: list[dict[str, Any]]) -> int:
    total = 0
    for m in messages:
        total += 4
        content = m.get("content")
        if isinstance(content, str):
            total += estimate_tokens(content)
        for tool_call in m.get("tool_calls") or []:
            total += estimate_tokens(json.dumps(tool_call)) + 8
    return total


# ----------------------------------------------------------------------------- agent

# ---------------------------------------------------------------- verification

# The pytest summary line, e.g. "1 failed, 30 passed, 2 warnings in 0.03s". Anchored on
# "in <float>s" and tolerant of pytest's "===" decorations and leading tool output.
PYTEST_SUMMARY_LINE = re.compile(r"^(?P<line>.*\bin [\d.]+s)", re.M)
PYTEST_COUNTS = re.compile(r"(\d+) (passed|failed|errors?)\b")


def parse_pytest_summary(output: str) -> tuple[int, int, int] | None:
    """(passed, failed, errors) from the last pytest summary line, or None if absent."""
    matches = list(PYTEST_SUMMARY_LINE.finditer(output))
    if not matches:
        return None
    counts = {"passed": 0, "failed": 0, "errors": 0}
    for number, keyword in PYTEST_COUNTS.findall(matches[-1].group("line")):
        counts["errors" if keyword.startswith("error") else keyword] = int(number)
    return counts["passed"], counts["failed"], counts["errors"]


class VerificationTracker:
    """Knows, without trusting the model, whether the working tree has been tested
    in its current state.

    Call `before_test_run()` right before a test command executes and `after_test_run()`
    with its output. A tree hash ties the result to the exact code that produced it:
    `is_verified()` is True only while the tree is unchanged since the last green run.
    """

    def __init__(self, workdir: Path, test_command: str | None):
        self.workdir = workdir
        self.test_command = test_command
        self.last_result: dict[str, Any] | None = None   # {passed, failed, errors, green, turn}
        self.last_green_hash: str | None = None
        self.last_green_turn: int | None = None
        self.runs = 0

    # --- command detection -------------------------------------------------

    @classmethod
    def detect_command(cls, workdir: Path) -> str | None:
        override = os.getenv("TEST_COMMAND", "").strip()
        if override:
            return override
        makefile = workdir / "Makefile"
        if makefile.is_file() and re.search(r"^test:\s", makefile.read_text(errors="replace"), re.M):
            return "make test"
        if any((workdir / f).exists() for f in ("pyproject.toml", "setup.py", "setup.cfg", "pytest.ini", "tox.ini")):
            return f"{sys.executable} -m pytest -q"
        if any(workdir.rglob("test_*.py")) or any(workdir.rglob("*_test.py")):
            return f"{sys.executable} -m pytest -q"
        return None

    def is_test_command(self, tool: str, arguments: dict[str, Any]) -> bool:
        if not self.test_command:
            return False
        if tool != "bash":
            return False
        command = str(arguments.get("command") or "")
        base = self.test_command.strip()
        if base in command:
            return True
        return "pytest" in command or command.strip() == "make test"

    # --- tree hash -----------------------------------------------------------

    def tree_hash(self) -> str:
        digest = hashlib.sha256()
        for path in sorted(self.workdir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.workdir)
            if any(part in HASH_SKIP_DIRS for part in rel.parts):
                continue
            if path.name == ".DS_Store":
                continue
            digest.update(str(rel).replace("\\", "/").encode())
            digest.update(b"\0")
            try:
                digest.update(hashlib.sha256(path.read_bytes()).digest())
            except OSError:
                digest.update(b"<unreadable>")
            digest.update(b"\0")
        return digest.hexdigest()

    # --- lifecycle -----------------------------------------------------------

    def before_test_run(self, turn: int) -> None:
        self._pending_hash = self.tree_hash()
        self._pending_turn = turn

    def after_test_run(self, output: str, exit_code: int | None = None) -> dict[str, Any]:
        summary = parse_pytest_summary(output)
        if summary is None:
            # make test / other runners: trust the exit code only.
            passed = failed = errors = None
            green = exit_code == 0
        else:
            passed, failed, errors = summary
            green = failed == 0 and errors == 0 and passed > 0
        self.runs += 1
        self.last_result = {"passed": passed, "failed": failed, "errors": errors,
                            "green": green, "turn": self._pending_turn, "exit_code": exit_code}
        if green:
            self.last_green_hash = getattr(self, "_pending_hash", None)
            self.last_green_turn = self._pending_turn
        return self.last_result

    def is_verified(self) -> bool:
        """True iff the last test run was green AND the tree is exactly as it was then."""
        if not self.last_result or not self.last_result["green"] or self.last_green_hash is None:
            return False
        return self.tree_hash() == self.last_green_hash

    def status_line(self, next_step: str = "") -> str:
        r = self.last_result
        if not r:
            tests = "tests: not run yet"
        elif r["green"]:
            tests = f"tests: {r['passed']} passed (turn {r['turn']})"
        else:
            parts = []
            if r["failed"]:
                parts.append(f"{r['failed']} failed")
            if r["errors"]:
                parts.append(f"{r['errors']} errors")
            if r["passed"]:
                parts.insert(0, f"{r['passed']} passed")
            tests = "tests: " + (", ".join(parts) or "red") + f" (turn {r['turn']})"
        if r and r["green"]:
            changed = "no" if self.is_verified() else "YES — re-run tests before finishing"
        else:
            changed = "n/a"
        line = f"{STATUS_MARKER} {tests} | code changed since: {changed}"
        if next_step:
            line += f" | next: {next_step}"
        return line


class Agent:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.workdir = cfg.workdir
        self.registry: dict[str, Tool] = {}
        self.skills: set[str] = set()
        self.exposed: set[str] = {"bash", "load_tools"}
        self.messages: list[dict[str, Any]] = []
        self.last_prompt_tokens: int | None = None
        self.last_call_message_count = 0
        self.last_tools_tokens = 0
        self.started_at = 0.0
        self.finished = False
        self.last_compaction_turn = 0
        self._truncation_prompts = 0
        self._task_message = ""
        self.verify = VerificationTracker(cfg.workdir, VerificationTracker.detect_command(cfg.workdir))
        self._final_test_runs = 0
        self.metrics: dict[str, Any] = {
            "turns": 0, "llm_calls": 0, "tool_calls": 0,
            "prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0,
            "compaction_calls": 0, "compaction_prompt_tokens": 0,
            "compaction_completion_tokens": 0, "unloaded_tool_calls": 0,
            "truncated_replies": 0,
            "summarizer_calls": 0, "summary_length_retries": 0, "summary_fallbacks": 0,
            "test_runs": 0, "final_test_reruns": 0, "stale_finishes_avoided": 0,
            "estimated_context_max": 0,
        }
        cfg.trace_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.trace_path = cfg.trace_dir / f"{stamp}-{cfg.tools}-{cfg.compaction}-{os.getpid()}.jsonl"
        self._register_tools()
        self._register_skills()

    # --- registration -----------------------------------------------------

    def _add(self, name: str, description: str, parameters: dict[str, Any], fn: Callable[..., str]) -> None:
        self.registry[name] = Tool(name, description, parameters, fn)

    def _register_tools(self) -> None:
        self._add("bash", "Execute a shell command in the workspace and return stdout/stderr.",
                  obj({"command": s("The bash command to execute.")}, ["command"]), self._tool_bash)
        self._add("load_tools", "Enable additional tools by name. Their full schemas become callable on the next turn.",
                  obj({"names": {"type": "array", "items": {"type": "string"},
                                 "description": "Tool names from the catalog."}}, ["names"]),
                  self._tool_load_tools)
        self._add("read_file", "Read a text file and return its lines with line numbers.",
                  obj({"path": s("File path relative to the workspace."),
                       "offset": i("First line, 1-based. Default 1."),
                       "limit": i("Maximum lines to return. Default 2000.")}, ["path"]),
                  self._tool_read_file)
        self._add("write_file", "Create or overwrite a file with the given content.",
                  obj({"path": s("File path relative to the workspace."),
                       "content": s("Full file content.")}, ["path", "content"]),
                  self._tool_write_file)
        self._add("edit_file", "Replace exact text in a file. Prefer this over rewriting whole files.",
                  obj({"path": s("File path relative to the workspace."),
                       "old_string": s("Exact text to replace."),
                       "new_string": s("Replacement text."),
                       "replace_all": b("Replace every occurrence instead of requiring a unique match.")},
                      ["path", "old_string", "new_string"]),
                  self._tool_edit_file)
        self._add("grep", "Search file contents with a regular expression.",
                  obj({"pattern": s("Regular expression."),
                       "path": s("File or directory to search. Default '.'."),
                       "glob": s("Only files matching this glob, e.g. '*.py'."),
                       "ignore_case": b("Case-insensitive search."),
                       "context": i("Lines of context around each match."),
                       "limit": i("Maximum matches. Default 100.")}, ["pattern"]),
                  self._tool_grep)
        self._add("glob", "Find files by glob pattern, e.g. '**/*.py'.",
                  obj({"pattern": s("Glob pattern."),
                       "path": s("Directory to search from. Default '.'.")}, ["pattern"]),
                  self._tool_glob)
        self._add("list_dir", "List directory entries, directories marked with a trailing slash.",
                  obj({"path": s("Directory path relative to the workspace. Default '.'.")}),
                  self._tool_list_dir)

    def _register_skills(self) -> None:
        skills_dir = self.workdir / "skills"
        if not skills_dir.is_dir():
            return
        for path in sorted(skills_dir.glob("*/SKILL.md")):
            name, description, _ = parse_skill(path)
            slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "skill"
            tool_name = f"skill_{slug}"
            self._add(tool_name, f"Skill: {description or name}",
                      obj({}), lambda p=path: self._tool_read_skill(p))
            self.skills.add(tool_name)

    # --- prompt & schemas -------------------------------------------------

    def system_prompt(self) -> str:
        base = f"""\
You are a coding agent working inside {self.workdir}.

You have one always-available tool: `bash` — it runs shell commands and returns stdout/stderr.
Workflow:
1. Plan what needs to be done.
2. Inspect files before editing.
3. Use `edit_file` for precise changes and `write_file` for new files.
4. Verify your work (tests, build, linters) before finishing.
5. Finish with a regular message and no tool call.

Rules:
- Paths are relative to the workspace root; anything outside it is rejected.
- Never run interactive commands; they will hang and time out.
- Use small targeted commands — tool output may be truncated.
- If a `[Status at last compaction]` line says the tests are green and the code has
  not changed since, the task is in a verified state: do NOT re-read files or re-run
  tests out of caution — finish, or continue only with the next step it names.
- Be concise. Explain what you are about to do before each command."""
        if self.cfg.tools != "dynamic":
            return base
        catalog = [f"- {name} — {self.registry[name].description}"
                   for name in self.registry if name not in self.exposed]
        return base + """

Tool schemas are NOT loaded yet. A short catalog is below. To enable tools, call
`load_tools` with their names; the full schemas become callable on the next turn.
Calling a tool that is not enabled returns an error.

Tool catalog:
""" + "\n".join(catalog)

    def active_schemas(self) -> list[dict[str, Any]]:
        if self.cfg.tools == "static":
            names = list(self.registry)
        else:
            names = [name for name in self.registry if name in self.exposed]
        return [schema(self.registry[name]) for name in names]

    def active_tool_names(self) -> list[str]:
        return [item["function"]["name"] for item in self.active_schemas()]

    # --- tool implementations --------------------------------------------

    def _resolve(self, raw: str) -> Path:
        path = Path(str(raw)).expanduser()
        if not path.is_absolute():
            path = self.workdir / path
        path = path.resolve()
        try:
            path.relative_to(self.workdir)
        except ValueError as exc:
            raise ValueError(f"path escapes workspace: {raw}") from exc
        return path

    def _rel(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.workdir))
        except ValueError:
            return str(path)

    def _iter_files(self, base: Path):
        if base.is_file():
            yield base
            return
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(self.workdir).parts):
                continue
            yield path

    def _tool_bash(self, command: str) -> str:
        try:
            proc = subprocess.run(command, shell=True, cwd=self.workdir, capture_output=True,
                                  text=True, timeout=self.cfg.bash_timeout)
            out = proc.stdout + (f"\nSTDERR:\n{proc.stderr}" if proc.stderr else "")
            return f"Exit code: {proc.returncode}\n{out}"
        except subprocess.TimeoutExpired:
            return f"Error: command timed out after {self.cfg.bash_timeout}s"

    def run_tests(self, turn: int) -> dict[str, Any]:
        """Run the project's test command through the tracker (used for the final re-run)."""
        assert self.verify.test_command
        self.verify.before_test_run(turn)
        self._last_test_output = self._tool_bash(self.verify.test_command)
        exit_code = int(re.match(r"Exit code: (\d+)", self._last_test_output).group(1)) if self._last_test_output.startswith("Exit code:") else None
        return self.verify.after_test_run(self._last_test_output, exit_code)

    def _tool_load_tools(self, names: Any) -> str:
        if isinstance(names, str):
            names = [names]
        if not isinstance(names, list):
            return "Error: names must be an array of tool names."
        loaded, unknown = [], []
        for raw in names:
            name = str(raw)
            if name in self.registry:
                if name not in self.exposed:
                    self.exposed.add(name)
                    loaded.append(name)
            else:
                unknown.append(name)
        parts = []
        if loaded:
            parts.append("Loaded: " + ", ".join(loaded) + ". Their schemas are available from your next turn.")
        if unknown:
            parts.append("Unknown tools: " + ", ".join(unknown)
                         + ". Available: " + ", ".join(n for n in self.registry if n not in self.exposed))
        return "\n".join(parts) or "No changes; those tools are already loaded."

    def _tool_read_skill(self, path: Path) -> str:
        name, _, body = parse_skill(path)
        return f"# Skill: {name}\n\n{body}"

    def _tool_read_file(self, path: str, offset: int = 1, limit: int = 2000) -> str:
        target = self._resolve(path)
        if not target.is_file():
            return f"Error: not a file: {path}"
        data = target.read_bytes()
        if b"\0" in data[:4096]:
            return f"Error: binary file: {path}"
        lines = data.decode("utf-8", errors="replace").splitlines()
        start = max(1, int(offset))
        end = min(len(lines), start - 1 + max(1, int(limit)))
        if start > len(lines):
            return f"Error: offset {start} is past the end ({len(lines)} lines)"
        numbered = [f"{n:>6}\t{lines[n - 1]}" for n in range(start, end + 1)]
        out = "\n".join(numbered)
        if end < len(lines):
            out += f"\n... ({len(lines) - end} more lines, {len(lines)} total)"
        return out or "(empty file)"

    def _tool_write_file(self, path: str, content: str) -> str:
        target = self._resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(content), encoding="utf-8")
        return f"Wrote {self._rel(target)} ({len(str(content).encode())} bytes)"

    def _tool_edit_file(self, path: str, old_string: str, new_string: str,
                        replace_all: bool = False) -> str:
        target = self._resolve(path)
        if not target.is_file():
            return f"Error: not a file: {path}"
        if old_string == "":
            return "Error: old_string must not be empty."
        text = target.read_text(encoding="utf-8", errors="replace")
        count = text.count(old_string)
        if count == 0:
            return f"Error: old_string not found in {self._rel(target)}"
        if count > 1 and not replace_all:
            return (f"Error: old_string occurs {count} times in {self._rel(target)}. "
                    "Add surrounding context or set replace_all=true.")
        replaced = count if replace_all else 1
        target.write_text(text.replace(old_string, new_string, count if replace_all else 1),
                          encoding="utf-8")
        return f"Edited {self._rel(target)} ({replaced} replacement(s))"

    def _tool_grep(self, pattern: str, path: str = ".", glob: str | None = None,
                   ignore_case: bool = False, context: int = 0, limit: int = 100) -> str:
        try:
            rx = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
        except re.error as exc:
            return f"Error: invalid regex: {exc}"
        base = self._resolve(path)
        if not base.exists():
            return f"Error: no such path: {path}"
        limit = max(1, int(limit))
        context = max(0, int(context))
        results: list[str] = []
        matched = 0
        truncated = False
        for file in self._iter_files(base):
            rel = self._rel(file)
            if glob and not (fnmatch.fnmatch(rel, glob) or fnmatch.fnmatch(file.name, glob)):
                continue
            try:
                if file.stat().st_size > 2_000_000:
                    continue
                lines = file.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for index, line in enumerate(lines):
                if not rx.search(line):
                    continue
                matched += 1
                for j in range(max(0, index - context), min(len(lines), index + context + 1)):
                    separator = ":" if j == index else "-"
                    results.append(f"{rel}{separator}{j + 1}{separator} {lines[j]}")
                if context:
                    results.append("--")
                if matched >= limit:
                    truncated = True
                    break
            if truncated:
                break
        if not results:
            return "No matches."
        if truncated:
            results.append(f"[stopped after {limit} matches]")
        return "\n".join(results)

    def _tool_glob(self, pattern: str, path: str = ".") -> str:
        base = self._resolve(path)
        if not base.exists():
            return f"Error: no such path: {path}"
        try:
            candidates = [base] if base.is_file() else list(base.rglob(pattern))
        except ValueError as exc:
            return f"Error: invalid glob: {exc}"
        matches = sorted({self._rel(p) for p in candidates
                          if p.is_file() and not any(part in SKIP_DIRS
                                                     for part in p.relative_to(self.workdir).parts)})
        if not matches:
            return "No files matched."
        if len(matches) > 1000:
            return "\n".join(matches[:1000]) + f"\n[1000 of {len(matches)} matches shown]"
        return "\n".join(matches)

    def _tool_list_dir(self, path: str = ".") -> str:
        target = self._resolve(path)
        if not target.is_dir():
            return f"Error: not a directory: {path}"
        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines = [f"{p.name}/" if p.is_dir() else p.name for p in entries[:500]]
        if len(entries) > 500:
            lines.append(f"[500 of {len(entries)} entries shown]")
        return "\n".join(lines) or "(empty directory)"

    # --- dispatch ---------------------------------------------------------

    def dispatch(self, name: str, arguments: dict[str, Any]) -> str:
        if name not in self.registry:
            return f"Error: unknown tool '{name}'"
        if name not in self.active_tool_names() and self.cfg.tools == "dynamic":
            self.metrics["unloaded_tool_calls"] += 1
            return (f"Error: tool '{name}' is not loaded. Call load_tools(names=[\"{name}\"]) "
                    "first; it becomes callable on the next turn.")
        try:
            if self.verify.test_command and self.verify.is_test_command(name, arguments):
                self.verify.before_test_run(self.metrics["turns"])
            result = self.registry[name].fn(**arguments)
        except TypeError as exc:
            return f"Error: bad arguments for {name}: {exc}"
        except Exception as exc:  # tool failures go back to the model, not up the stack
            return f"Error calling {name}: {exc}"
        result = str(result)
        if len(result) > self.cfg.max_tool_output:
            result = (result[: self.cfg.max_tool_output]
                      + f"\n... [truncated {len(result) - self.cfg.max_tool_output} chars]")
        return result

    # --- LLM --------------------------------------------------------------

    def _call_llm(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None,
                  max_tokens: int, purpose: str) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
        payload: dict[str, Any] = {"model": self.cfg.model, "messages": messages,
                                   "temperature": 0.1, "max_tokens": max_tokens}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {self.cfg.api_key}"}
        url = f"{self.cfg.base_url}/chat/completions"
        response = None
        started = time.monotonic()
        for attempt in range(1, 4):
            try:
                response = requests.post(url, json=payload, headers=headers, timeout=self.cfg.timeout)
            except requests.RequestException as exc:
                if attempt == 3:
                    raise LLMError(f"LLM request failed ({self.cfg.base_url}): {exc}") from exc
                time.sleep(2 ** (attempt - 1))
                continue
            if response.status_code == 429 or 500 <= response.status_code < 600:
                if attempt == 3:
                    break
                time.sleep(2 ** (attempt - 1))
                continue
            break
        if response is None:
            raise LLMError("LLM request failed: no response")
        latency_ms = int((time.monotonic() - started) * 1000)
        if response.status_code == 400 and re.search(r"context|too long|maximum tokens",
                                                     response.text, re.I):
            raise ContextOverflow(response.text[:1000])
        if response.status_code >= 400:
            raise LLMError(f"LLM HTTP {response.status_code}: {response.text[:2000]}")
        data = response.json()
        choice = data["choices"][0]
        message = choice["message"]
        usage = data.get("usage") or {}
        if isinstance(usage, dict):
            usage = {**usage, "_finish_reason": choice.get("finish_reason")}
        content = (message.get("content") or "").strip()
        tool_calls = message.get("tool_calls") or []
        self._record_usage(usage, purpose, messages, tools)
        self._trace({"event": "llm", "purpose": purpose, "turn": self.metrics["turns"],
                     "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                     "completion_tokens": int(usage.get("completion_tokens") or 0),
                     "tools_exposed": [t["function"]["name"] for t in (tools or [])],
                     "finish_reason": choice.get("finish_reason"), "latency_ms": latency_ms})
        return content, tool_calls, usage

    def _record_usage(self, usage: dict[str, Any], purpose: str,
                      messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None) -> None:
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        cached_tokens = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        self.metrics["llm_calls"] += 1
        self.metrics["prompt_tokens"] += prompt_tokens
        self.metrics["completion_tokens"] += completion_tokens
        self.metrics["cached_tokens"] += cached_tokens
        if purpose == "compaction":
            self.metrics["compaction_prompt_tokens"] += prompt_tokens
            self.metrics["compaction_completion_tokens"] += completion_tokens
        else:
            # Providers that omit usage leave the anchor unset so the char heuristic takes over.
            self.last_prompt_tokens = prompt_tokens or None
            self.last_call_message_count = len(messages)
            self.last_tools_tokens = estimate_tokens(json.dumps(tools or []))

    # --- context management ------------------------------------------------

    def _estimate_context(self, tools: list[dict[str, Any]]) -> int:
        tools_tokens = estimate_tokens(json.dumps(tools))
        if self.last_prompt_tokens is None:
            return estimate_messages(self.messages) + tools_tokens
        new_messages = self.messages[self.last_call_message_count:]
        return self.last_prompt_tokens + estimate_messages(new_messages) + max(
            0, tools_tokens - self.last_tools_tokens)

    def _maybe_compact(self) -> None:
        if self.cfg.compaction != "on":
            return
        threshold = self.cfg.context_window * self.cfg.compact_at
        estimated = self._estimate_context(self.active_schemas())
        if estimated < threshold:
            return
        turns_since = self.metrics["turns"] - self.last_compaction_turn
        if self.last_compaction_turn and turns_since < self.cfg.compact_min_turns:
            # Cooldown: a compaction that leaves us near the threshold must not fire
            # again every single turn — otherwise the summarizer outspends the task.
            print(f"🗜  Context at ~{estimated} tokens (limit {threshold:.0f}) — "
                  f"cooldown, {self.cfg.compact_min_turns - turns_since} turn(s) left")
            return
        print(f"🗜  Context at ~{estimated} tokens (limit {threshold:.0f}) — compacting")
        self._compact()
        # Cooldown applies even if little was compactable: a single huge turn would
        # otherwise be re-checked (and re-elided) on every subsequent turn.
        self.last_compaction_turn = self.metrics["turns"]

    def _recent_cut(self) -> int:
        """Index where the summarized prefix ends: keep whole turns from the end while
        they fit in KEEP_RECENT_RATIO of the window, always keeping at least the last one."""
        messages = self.messages
        starts = [index for index, m in enumerate(messages)
                  if m.get("role") == "assistant" and m.get("tool_calls")]
        if not starts:
            return max(2, len(messages) - 2)
        budget = max(1, int(self.cfg.context_window * self.cfg.keep_recent_ratio))
        cut = starts[-1]
        used = 0
        for position in range(len(starts) - 1, -1, -1):
            start = starts[position]
            end = starts[position + 1] if position + 1 < len(starts) else len(messages)
            size = estimate_messages(messages[start:end])
            if position != len(starts) - 1 and used + size > budget:
                break
            used += size
            cut = start
        return max(2, cut)

    def _elide_tool_results(self, start: int, end: int) -> int:
        count = 0
        for index in range(start, end):
            message = self.messages[index]
            if message.get("role") != "tool":
                continue
            content = str(message.get("content") or "")
            if content.startswith("[tool result elided"):
                continue
            head = content[:300]
            tail = content[-200:] if len(content) > 500 else ""
            message["content"] = (f"[tool result elided: {len(content)} chars]\n{head}"
                                  + (f"\n...\n{tail}" if tail else ""))
            count += 1
        return count

    def _reset_anchor(self) -> None:
        self.last_prompt_tokens = None
        self.last_call_message_count = len(self.messages)
        self.last_tools_tokens = estimate_tokens(json.dumps(self.active_schemas()))

    def _compact(self, force: bool = False) -> None:
        if len(self.messages) <= 3:
            return
        before_messages = len(self.messages)
        before_est = self._estimate_context(self.active_schemas())
        cut = self._recent_cut()
        if cut <= 2:
            # Nothing older than the last turn to summarize. Still elide what we can
            # (free) and count it, so the cooldown applies instead of retrying every turn.
            elided = self._elide_tool_results(2, len(self.messages))
            self._reset_anchor()
            if elided or force:
                self.metrics["compaction_calls"] += 1
                after_est = self._estimate_context(self.active_schemas())
                print(f"🗜  Nothing to summarize — elided {elided} tool result(s) "
                      f"(~{before_est} → ~{after_est} tokens)")
                self._trace({"event": "compaction", "turn": self.metrics["turns"], "strategy": "elide-only", "forced": force,
                             "elided_tool_results": elided,
                             "messages_before": before_messages, "messages_after": len(self.messages),
                             "est_before": before_est, "est_after": after_est, "summary_chars": 0})
            return
        # Summarize from the FULL prefix — eliding first would hand the summarizer
        # already-truncated tool output and it would have nothing left to preserve.
        # Start at 1, not 2: messages[1] is the task message and it carries the PREVIOUS
        # summary, which the summarizer must see so facts survive across several
        # compactions instead of being rewritten from scratch each time.
        summary = self._summarize(self.messages[1:cut])
        if summary is None:
            # Summarizer unavailable: keep the history but elide tool results.
            elided = self._elide_tool_results(2, cut)
            self._reset_anchor()
            self.metrics["compaction_calls"] += 1
            after_est = self._estimate_context(self.active_schemas())
            print(f"⚠️  Summary unavailable — kept history with {elided} tool results elided "
                  f"(~{before_est} → ~{after_est} tokens)")
            self._trace({"event": "compaction", "turn": self.metrics["turns"], "strategy": "elide-only", "forced": force,
                         "elided_tool_results": elided,
                         "messages_before": before_messages, "messages_after": len(self.messages),
                         "est_before": before_est, "est_after": after_est, "summary_chars": 0})
            return
        # The summarized prefix is replaced by the summary whole, so nothing is elided.
        elided = 0
        recent = self.messages[cut:]
        task = self._task_message
        # The new summary REPLACES the previous one (it was written with the previous
        # summary in view), so the task message stays bounded across many compactions.
        # A mechanical status line goes on top so the model sees test state without
        # reading the summary and can stop early when everything is green and unchanged.
        if summary:
            next_step = next((ln.strip() for ln in reversed(summary.splitlines())
                              if ln.strip() and not ln.strip().startswith(("#", "-", "*"))), "")
            status = self.verify.status_line(clip_text(next_step, 160))
            task_with_summary = f"{status}\n\n{task}\n\n{SUMMARY_MARKER}\n{summary}"
        else:
            task_with_summary = task
        self.messages = [self.messages[0], {"role": "user", "content": task_with_summary}] + recent
        self._reset_anchor()
        self.metrics["compaction_calls"] += 1
        after_est = self._estimate_context(self.active_schemas())
        print(f"🗜  Compacted {before_messages} → {len(self.messages)} messages, "
              f"~{before_est} → ~{after_est} tokens")
        self._trace({"event": "compaction", "turn": self.metrics["turns"], "strategy": "elide+summary", "forced": force,
                     "elided_tool_results": elided,
                     "messages_before": before_messages, "messages_after": len(self.messages),
                     "est_before": before_est, "est_after": after_est,
                     "summary_chars": len(summary), "summary": summary})

    def _summarize(self, prefix: list[dict[str, Any]]) -> str | None:
        """Up to two attempts. A reply that hit max_tokens is NOT a summary (it looks
        complete but is cut mid-thought), so: length -> retry once with a terse
        prompt at the same budget; length again or empty -> None (caller falls back
        to eliding tool results and keeps the history)."""
        limit = max(6000, int(self.cfg.context_window * 3))
        text = clip_text(self._flatten(prefix), limit) or "(nothing to summarize)"
        max_tokens = int(min(1500, max(1024, self.cfg.context_window * 0.08)))
        for attempt, prompt in enumerate((COMPACT_SYSTEM_PROMPT, COMPACT_RETRY_SYSTEM_PROMPT), 1):
            self.metrics["summarizer_calls"] += 1
            try:
                content, _, usage = self._call_llm(
                    [{"role": "system", "content": prompt}, {"role": "user", "content": text}],
                    None, max_tokens, "compaction")
            except (ContextOverflow, LLMError) as exc:
                print(f"⚠️  Summary attempt {attempt} failed ({str(exc)[:200]})")
                break
            finish = usage.get("_finish_reason")
            self._trace({"event": "summary_attempt", "turn": self.metrics["turns"],
                         "attempt": attempt, "finish_reason": finish,
                         "content_chars": len(content or "")})
            if finish == "length":
                print(f"✂️  Summary attempt {attempt} cut off at max_tokens={max_tokens}"
                      + (" — retrying with a terse prompt" if attempt == 1 else " — falling back to elide"))
                self.metrics["summary_length_retries"] += 1 if attempt == 1 else 0
                continue
            if not content:
                print(f"⚠️  Summary attempt {attempt} came back empty (finish_reason={finish})")
                break
            return content
        self.metrics["summary_fallbacks"] += 1
        return None

    @staticmethod
    def _flatten(messages: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for message in messages:
            role = message.get("role")
            if role == "assistant":
                if message.get("content"):
                    parts.append(f"ASSISTANT: {message['content']}")
                for tool_call in message.get("tool_calls") or []:
                    fn = tool_call.get("function") or {}
                    parts.append(f"TOOL CALL {fn.get('name')}: {fn.get('arguments')}")
            elif role == "tool":
                # Keep whole source documents (SPEC/README) for the summarizer; they are the
                # facts that must survive compaction. Long command output is still trimmed.
                text = str(message.get('content'))
                parts.append(f"TOOL RESULT: {text[:8000]}")
            else:
                parts.append(f"{str(role).upper()}: {message.get('content')}")
        return "\n".join(parts)

    # --- tracing & summary -------------------------------------------------

    def _trace(self, event: dict[str, Any]) -> None:
        record = {"ts": utc_now(), **event}
        with self.trace_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _finish(self, status: str) -> None:
        if self.finished:
            return
        self.finished = True
        self.metrics["elapsed_s"] = round(time.monotonic() - self.started_at, 2) if self.started_at else 0.0
        summary = {
            "event": "run_summary",
            "status": status,
            "model": self.cfg.model,
            "tools_mode": self.cfg.tools,
            "compaction_mode": self.cfg.compaction,
            "turns": self.metrics["turns"],
            "llm_calls": self.metrics["llm_calls"],
            "tool_calls": self.metrics["tool_calls"],
            "prompt_tokens": self.metrics["prompt_tokens"],
            "completion_tokens": self.metrics["completion_tokens"],
            "cached_tokens": self.metrics["cached_tokens"],
            "total_tokens": self.metrics["prompt_tokens"] + self.metrics["completion_tokens"],
            "compaction_calls": self.metrics["compaction_calls"],
            "compaction_prompt_tokens": self.metrics["compaction_prompt_tokens"],
            "compaction_completion_tokens": self.metrics["compaction_completion_tokens"],
            "summarizer_calls": self.metrics["summarizer_calls"],
            "summary_length_retries": self.metrics["summary_length_retries"],
            "summary_fallbacks": self.metrics["summary_fallbacks"],
            "test_runs": self.metrics["test_runs"],
            "final_test_reruns": self.metrics["final_test_reruns"],
            "stale_finishes_avoided": self.metrics["stale_finishes_avoided"],
            "verified_at_finish": self.verify.is_verified(),
            "unloaded_tool_calls": self.metrics["unloaded_tool_calls"],
            "truncated_replies": self.metrics["truncated_replies"],
            "estimated_context_max": self.metrics["estimated_context_max"],
            "elapsed_s": self.metrics["elapsed_s"],
            "trace_file": str(self.trace_path),
        }
        self._trace(summary)
        print(f"\n📊 tokens: {summary['prompt_tokens']} in / {summary['completion_tokens']} out"
              f" | turns {summary['turns']} | tool calls {summary['tool_calls']}"
              f" | compactions {summary['compaction_calls']} | {summary['elapsed_s']}s")
        print(f"📄 trace: {self.trace_path}")
        print("RUN_SUMMARY " + json.dumps(summary, ensure_ascii=False))

    # --- main loop ---------------------------------------------------------

    def _call_turn(self) -> tuple[str, list[dict[str, Any]], dict[str, Any]]:
        overflow_retry = False
        while True:
            tools = self.active_schemas()
            estimated = self._estimate_context(tools)
            self.metrics["estimated_context_max"] = max(self.metrics["estimated_context_max"], estimated)
            try:
                return self._call_llm(self.messages, tools, self.cfg.max_output_tokens, "main")
            except ContextOverflow:
                if self.cfg.compaction != "on" or overflow_retry:
                    raise
                print("⚠️  Provider reported context overflow — compacting and retrying")
                self._compact(force=True)
                overflow_retry = True

    TRUNCATION_NOTICE = ("Your last reply was cut off at the maximum output length before it was "
                        "complete. Continue from where you stopped. Prefer several smaller tool calls "
                        "(e.g. one write_file per module) over one large command.")

    def _handle_truncation(self, content: str) -> bool:
        """A reply that hit max_tokens without a tool call is NOT a finished answer.
        Nudge the model to continue; give up after max_truncation_prompts nudges."""
        if self._truncation_prompts >= self.cfg.max_truncation_prompts:
            return False
        self._truncation_prompts += 1
        self.metrics["truncated_replies"] += 1
        print(f"✂️  Reply truncated at max_tokens ({self.cfg.max_output_tokens}) — asking the model to continue "
              f"({self._truncation_prompts}/{self.cfg.max_truncation_prompts})")
        self._trace({"event": "truncation", "turn": self.metrics["turns"],
                     "nudge": self._truncation_prompts, "content_chars": len(content)})
        self.messages.append({"role": "assistant", "content": content or "(empty)"})
        self.messages.append({"role": "user", "content": self.TRUNCATION_NOTICE})
        return True

    STALE_TEST_NOTICE = ("You were about to finish, but the code changed after the last green test run, "
                         "so I re-ran the tests. Result below. If anything fails, fix it and re-run the "
                         "tests; if everything passes, finish.")

    def _final_verify(self, turn: int, content: str) -> bool:
        """Called when the model wants to finish. If tests exist and the tree is not in
        a verified-green state, run the tests once more ourselves. Red -> hand the output
        back to the model and keep going. Green -> remember it and let it finish.
        Bounded by MAX_FINAL_TEST_RUNS so a model that keeps breaking things cannot loop."""
        if not self.verify.test_command or self.verify.is_verified():
            return False
        if self._final_test_runs >= self.cfg.max_final_test_runs:
            return False
        self._final_test_runs += 1
        self.metrics["final_test_reruns"] += 1
        was_green = bool(self.verify.last_result and self.verify.last_result["green"])
        print(f"🔁  {'Code changed since the last green test run' if was_green else 'Tests not green yet'}"
              f" — re-running `{self.verify.test_command}` ({self._final_test_runs}/{self.cfg.max_final_test_runs})")
        result = self.run_tests(turn)
        self._trace({"event": "final_test_run", "turn": turn, "attempt": self._final_test_runs, **result})
        if result["green"]:
            if was_green:
                self.metrics["stale_finishes_avoided"] += 1
            print(f"   → green ({result['passed']} passed). Finishing is safe.")
            return False
        self.metrics["stale_finishes_avoided"] += 1
        print(f"   → RED ({result['failed']} failed, {result['errors']} errors). Handing back to the model.")
        self.messages.append({"role": "assistant", "content": content or "(finish attempt)"})
        self.messages.append({"role": "user", "content": self.STALE_TEST_NOTICE + "\n\n" + clip_text(self._last_test_output, 6000)})
        return True

    def run(self, task: str) -> str:
        self._task_message = task
        self.messages = [{"role": "system", "content": self.system_prompt()},
                         {"role": "user", "content": task}]
        self.started_at = time.monotonic()
        self._trace({"event": "run_start", "task": task, "model": self.cfg.model,
                     "tools_mode": self.cfg.tools, "compaction_mode": self.cfg.compaction,
                     "workdir": str(self.workdir), "context_window": self.cfg.context_window,
                     "compact_at": self.cfg.compact_at, "max_turns": self.cfg.max_turns,
                     "skills": sorted(self.skills)})
        status = "max_turns"
        try:
            for turn in range(1, self.cfg.max_turns + 1):
                self.metrics["turns"] = turn
                print(f"\n{'=' * 60}\n🔄 Turn {turn}  [{self.cfg.tools}/{self.cfg.compaction}]\n{'=' * 60}")
                self._maybe_compact()
                content, tool_calls, usage = self._call_turn()
                if content:
                    print(f"\n🤖 {content}")
                if not tool_calls:
                    if usage.get("_finish_reason") == "length" and self._handle_truncation(content):
                        continue
                    if self._final_verify(turn, content):
                        continue
                    print("(no text output)" if not content else "")
                    print("✅ Agent finished"
                          + ("" if not self.verify.test_command else
                             (" — verified" if self.verify.is_verified() else " — NOT verified")))
                    status = "finished"
                    break
                self.messages.append({"role": "assistant", "content": content or None,
                                      "tool_calls": tool_calls})
                for tool_call in tool_calls:
                    self.metrics["tool_calls"] += 1
                    function = tool_call["function"]["name"]
                    raw_arguments = tool_call["function"].get("arguments") or "{}"
                    tool_call_id = tool_call["id"]
                    print(f"\n🔧 Tool: {function}({clip_text(raw_arguments, 300)})")
                    try:
                        arguments = json.loads(raw_arguments)
                    except json.JSONDecodeError as exc:
                        result = f"Error: invalid tool arguments JSON: {exc}"
                    else:
                        if not isinstance(arguments, dict):
                            result = f"Error: tool arguments must be a JSON object, got {type(arguments).__name__}"
                        else:
                            result = self.dispatch(function, arguments)
                            if self.verify.test_command and self.verify.is_test_command(function, arguments):
                                # Snapshot was taken in dispatch() right before the command ran.
                                exit_code = int(re.match(r"Exit code: (\d+)", result).group(1)) if result.startswith("Exit code:") else None
                                self.verify.after_test_run(result, exit_code)
                                self.metrics["test_runs"] = self.verify.runs
                                self._trace({"event": "test_run", "turn": turn, **{k: self.verify.last_result[k] for k in ("passed", "failed", "errors", "green")}})
                    print(f"   → {clip_text(result, 500)}")
                    self._trace({"event": "tool", "turn": turn, "name": function,
                                 "arguments": clip_text(raw_arguments, 2000),
                                 "result_chars": len(result)})
                    self.messages.append({"role": "tool", "tool_call_id": tool_call_id,
                                          "content": result})
            else:
                print(f"\n⚠️  Max turns ({self.cfg.max_turns}) reached. Stopping.")
        except Exception as exc:
            status = "error"
            print(f"\n❌ {exc}")
        finally:
            self._finish(status)
        return status


class LLMError(RuntimeError):
    pass


class ContextOverflow(LLMError):
    pass


# ------------------------------------------------------------------------------ CLI

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="loolaharness v2 — agent baseline with dynamic tools and context compaction.",
        epilog="Example: .venv/bin/python agent2.py 'fix the failing test' --tools static --compaction off",
    )
    parser.add_argument("prompt", nargs="*", help="task for the agent")
    parser.add_argument("--workdir", help="workspace root (default: current directory)")
    parser.add_argument("--tools", choices=["static", "dynamic"],
                        help="static exposes every schema on every request; dynamic loads on demand")
    parser.add_argument("--compaction", choices=["on", "off"], help="context compaction")
    parser.add_argument("--max-turns", type=int, help="safety cap on turns")
    parser.add_argument("--context-window", type=int, help="context window in tokens")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    task = " ".join(args.prompt).strip()
    if not task:
        print("No task provided. Exiting.")
        return 1
    cfg = Config.from_args(args)
    cfg.validate()
    agent = Agent(cfg)
    status = agent.run(task)
    return 0 if status == "finished" else 1


if __name__ == "__main__":
    sys.exit(main())
