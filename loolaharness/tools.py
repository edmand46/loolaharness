"""The tools the model can call, and the workspace they are allowed to touch.

A `Toolbox` owns the registry of one run. Two tools are always exposed — `bash` and
`load_tools`; the rest are deferred until the model loads them by name (dynamic mode) or
exposed from the start (static mode). A tool returns its errors as text: they go back to
the model, never up the stack. Every path resolves to a file under the workspace.
"""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

from loolaharness.config import Config
from loolaharness.reporting import Reporter
from loolaharness.text import clip_text
from loolaharness.verification import VerificationTracker

# Never searched and never listed: version control, environments, build output, traces.
SKIP_DIRS = frozenset({".git", ".venv", "__pycache__", "node_modules", "traces",
                       "dist", "build", ".mypy_cache", ".pytest_cache"})

# The harness's own credentials. They are loaded into the environment for the API client
# and must stop there: a command the model asked for could quote them back into its
# context, the console and every log that copies tool output.
SECRET_PREFIXES = ("LLM_",)


def child_env() -> dict[str, str]:
    """The environment of a shell command: everything the harness has, minus the secrets."""
    return {name: value for name, value in os.environ.items() if not name.startswith(SECRET_PREFIXES)}


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    fn: Callable[..., str]


def schema(tool: Tool) -> dict[str, Any]:
    """The tool as the endpoint's `tools` array wants it."""
    return {"type": "function",
            "function": {"name": tool.name, "description": tool.description, "parameters": tool.parameters}}


# --- JSON-schema builders: `object_schema({"path": string("…")}, ["path"])` reads as what it builds.

def object_schema(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": required or [],
            "additionalProperties": False}


def string(description: str) -> dict[str, Any]:
    return {"type": "string", "description": description}


def integer(description: str) -> dict[str, Any]:
    return {"type": "integer", "description": description}


def boolean(description: str) -> dict[str, Any]:
    return {"type": "boolean", "description": description}


# --- the workspace -------------------------------------------------------------------

class Workspace:
    """The sandbox: every path a tool touches resolves to a file under `root`."""

    def __init__(self, root: Path, bash_timeout: int):
        self.root = root
        self.bash_timeout = bash_timeout

    def resolve(self, raw: str) -> Path:
        path = Path(str(raw)).expanduser()
        if not path.is_absolute():
            path = self.root / path
        path = path.resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(f"path escapes workspace: {raw}") from exc
        return path

    def relative(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)

    def files(self, base: Path) -> Iterator[Path]:
        """Files under `base`, skipping the directories nobody wants searched."""
        if base.is_file():
            yield base
            return
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.relative_to(self.root).parts):
                continue
            yield path

    def run(self, command: str) -> tuple[str, int | None]:
        """Run a shell command in the root. A timeout yields (message, None)."""
        try:
            proc = subprocess.run(command, shell=True, cwd=self.root, capture_output=True, text=True,
                                  timeout=self.bash_timeout, env=child_env())
            out = proc.stdout + (f"\nSTDERR:\n{proc.stderr}" if proc.stderr else "")
            return f"Exit code: {proc.returncode}\n{out}", proc.returncode
        except subprocess.TimeoutExpired:
            return f"Error: command timed out after {self.bash_timeout}s", None


def parse_skill(path: Path) -> tuple[str, str, str]:
    """(name, description, body) of a SKILL.md file with YAML front matter."""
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


# --- the file tools: free functions over a workspace ---------------------------------

def read_file(ws: Workspace, path: str, offset: int = 1, limit: int = 2000) -> str:
    target = ws.resolve(path)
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


def write_file(ws: Workspace, path: str, content: str) -> str:
    target = ws.resolve(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(content), encoding="utf-8")
    return f"Wrote {ws.relative(target)} ({len(str(content).encode())} bytes)"


def edit_file(ws: Workspace, path: str, old_string: str, new_string: str, replace_all: bool = False) -> str:
    target = ws.resolve(path)
    if not target.is_file():
        return f"Error: not a file: {path}"
    if old_string == "":
        return "Error: old_string must not be empty."
    text = target.read_text(encoding="utf-8", errors="replace")
    count = text.count(old_string)
    if count == 0:
        return f"Error: old_string not found in {ws.relative(target)}"
    if count > 1 and not replace_all:
        return (f"Error: old_string occurs {count} times in {ws.relative(target)}. "
                "Add surrounding context or set replace_all=true.")
    target.write_text(text.replace(old_string, new_string, count if replace_all else 1), encoding="utf-8")
    return f"Edited {ws.relative(target)} ({count if replace_all else 1} replacement(s))"


def grep(ws: Workspace, pattern: str, path: str = ".", glob: str | None = None, ignore_case: bool = False,
         context: int = 0, limit: int = 100) -> str:
    try:
        rx = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as exc:
        return f"Error: invalid regex: {exc}"
    base = ws.resolve(path)
    if not base.exists():
        return f"Error: no such path: {path}"
    limit = max(1, int(limit))
    context = max(0, int(context))
    results: list[str] = []
    matched = 0
    truncated = False
    for file in ws.files(base):
        rel = ws.relative(file)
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


def glob_files(ws: Workspace, pattern: str, path: str = ".") -> str:
    base = ws.resolve(path)
    if not base.exists():
        return f"Error: no such path: {path}"
    try:
        candidates = [base] if base.is_file() else list(base.rglob(pattern))
    except ValueError as exc:
        return f"Error: invalid glob: {exc}"
    matches = sorted({ws.relative(p) for p in candidates
                      if p.is_file() and not any(part in SKIP_DIRS for part in p.relative_to(ws.root).parts)})
    if not matches:
        return "No files matched."
    if len(matches) > 1000:
        return "\n".join(matches[:1000]) + f"\n[1000 of {len(matches)} matches shown]"
    return "\n".join(matches)


def list_dir(ws: Workspace, path: str = ".") -> str:
    target = ws.resolve(path)
    if not target.is_dir():
        return f"Error: not a directory: {path}"
    entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    lines = [f"{p.name}/" if p.is_dir() else p.name for p in entries[:500]]
    if len(entries) > 500:
        lines.append(f"[500 of {len(entries)} entries shown]")
    return "\n".join(lines) or "(empty directory)"


# --- the registry ----------------------------------------------------------------------

class Toolbox:
    """What exists, what is exposed, and how a call is executed."""

    def __init__(self, cfg: Config, verify: VerificationTracker, report: Reporter):
        self.cfg = cfg
        self.verify = verify
        self.report = report
        self.workspace = Workspace(cfg.workdir, cfg.bash_timeout)
        self.registry: dict[str, Tool] = {}
        self.exposed: set[str] = {"bash", "load_tools"}
        self.skills: set[str] = set()
        self._register_tools()
        self._register_skills()

    # --- registration -------------------------------------------------------

    def _add(self, name: str, description: str, parameters: dict[str, Any],
             fn: Callable[..., str]) -> None:
        self.registry[name] = Tool(name, description, parameters, fn)

    def _register_tools(self) -> None:
        ws = self.workspace
        self._add("bash", "Execute a shell command in the workspace and return stdout/stderr.",
                  object_schema({"command": string("The bash command to execute.")}, ["command"]), self._bash)
        self._add("load_tools", "Enable additional tools by name. Their full schemas become callable on the next turn.",
                  object_schema({"names": {"type": "array", "items": {"type": "string"},
                                           "description": "Tool names from the catalog."}}, ["names"]),
                  self._load_tools)
        self._add("read_file", "Read a text file and return its lines with line numbers.",
                  object_schema({"path": string("File path relative to the workspace."),
                                 "offset": integer("First line, 1-based. Default 1."),
                                 "limit": integer("Maximum lines to return. Default 2000.")}, ["path"]),
                  partial(read_file, ws))
        self._add("write_file", "Create or overwrite a file with the given content.",
                  object_schema({"path": string("File path relative to the workspace."),
                                 "content": string("Full file content.")}, ["path", "content"]),
                  partial(write_file, ws))
        self._add("edit_file", "Replace exact text in a file. Prefer this over rewriting whole files.",
                  object_schema({"path": string("File path relative to the workspace."),
                                 "old_string": string("Exact text to replace."),
                                 "new_string": string("Replacement text."),
                                 "replace_all": boolean("Replace every occurrence instead of requiring "
                                                        "a unique match.")},
                                ["path", "old_string", "new_string"]),
                  partial(edit_file, ws))
        self._add("grep", "Search file contents with a regular expression.",
                  object_schema({"pattern": string("Regular expression."),
                                 "path": string("File or directory to search. Default '.'."),
                                 "glob": string("Only files matching this glob, e.g. '*.py'."),
                                 "ignore_case": boolean("Case-insensitive search."),
                                 "context": integer("Lines of context around each match."),
                                 "limit": integer("Maximum matches. Default 100.")}, ["pattern"]),
                  partial(grep, ws))
        self._add("glob", "Find files by glob pattern, e.g. '**/*.py'.",
                  object_schema({"pattern": string("Glob pattern."),
                                 "path": string("Directory to search from. Default '.'.")}, ["pattern"]),
                  partial(glob_files, ws))
        self._add("list_dir", "List directory entries, directories marked with a trailing slash.",
                  object_schema({"path": string("Directory path relative to the workspace. Default '.'.")}),
                  partial(list_dir, ws))

    def _register_skills(self) -> None:
        """Every `<workdir>/skills/*/SKILL.md` becomes a deferred `skill_<name>` tool that
        returns the skill's body."""
        skills_dir = self.cfg.workdir / "skills"
        if not skills_dir.is_dir():
            return
        for path in sorted(skills_dir.glob("*/SKILL.md")):
            name, description, _ = parse_skill(path)
            slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "skill"
            tool_name = f"skill_{slug}"
            self._add(tool_name, f"Skill: {description or name}", object_schema({}),
                      partial(self._read_skill, path))
            self.skills.add(tool_name)

    # --- what the model sees ------------------------------------------------

    def active_names(self) -> list[str]:
        """Static mode exposes every schema on every request; dynamic only the loaded ones."""
        if self.cfg.tools == "static":
            return list(self.registry)
        return [name for name in self.registry if name in self.exposed]

    def schemas(self) -> list[dict[str, Any]]:
        return [schema(self.registry[name]) for name in self.active_names()]

    def deferred(self) -> list[tuple[str, str]] | None:
        """(name, description) of the tools not exposed yet — the system prompt's catalog.
        None in static mode, where every schema is exposed from the start."""
        if self.cfg.tools != "dynamic":
            return None
        return [(tool.name, tool.description) for name, tool in self.registry.items() if name not in self.exposed]

    # --- execution ----------------------------------------------------------

    def dispatch(self, name: str, arguments: dict[str, Any], turn: int) -> str:
        """Execute one tool call and return what the model gets to see."""
        if name not in self.registry:
            return f"Error: unknown tool '{name}'"
        if name not in self.active_names() and self.cfg.tools == "dynamic":
            self.report.metrics.unloaded_tool_calls += 1
            return (f"Error: tool '{name}' is not loaded. Call load_tools(names=[\"{name}\"]) "
                    "first; it becomes callable on the next turn.")
        try:
            if self.verify.is_test_command(name, arguments):
                # The harness runs the canonical command; the model sees head and tail of
                # the output, so pytest's counts survive.
                outcome, output = self.run_test_command(turn)
                self.report.test_run(outcome)
                result = clip_text(output, self.cfg.max_tool_output)
            else:
                result = self.registry[name].fn(**arguments)
        except TypeError as exc:
            return f"Error: bad arguments for {name}: {exc}"
        except Exception as exc:  # tool failures go back to the model, not up the stack
            return f"Error calling {name}: {exc}"
        result = str(result)
        if len(result) > self.cfg.max_tool_output:
            cut = self.cfg.max_tool_output
            result = result[:cut] + f"\n... [truncated {len(result) - cut} chars]"
        return result

    def run_test_command(self, turn: int) -> tuple[dict[str, Any], str]:
        """Run the configured test command: (outcome, full output). The outcome is tied to
        the tree as it was when the command started."""
        assert self.verify.test_command
        self.verify.before_test_run(turn)
        output, exit_code = self.workspace.run(self.verify.test_command)
        return self.verify.after_test_run(output, exit_code), output

    # --- the two tools that need the toolbox's state -------------------------

    def _bash(self, command: str) -> str:
        return self.workspace.run(command)[0]

    def _load_tools(self, names: Any) -> str:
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

    def _read_skill(self, path: Path) -> str:
        name, _, body = parse_skill(path)
        return f"# Skill: {name}\n\n{body}"
