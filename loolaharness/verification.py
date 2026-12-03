"""Verification the harness can trust: is the whole test suite green on exactly this tree?

`VerificationTracker` never takes the model's word for it. It recognises the configured
test command however the model spells it, runs the canonical command itself, and ties a
green result to a hash of the working tree. `is_verified()` stays True only while the tree
is unchanged since that run, so an edit after the tests invalidates them without anyone
having to notice.
"""
from __future__ import annotations

import hashlib
import re
import shlex
import shutil
from pathlib import Path
from typing import Any

from loolaharness.prompts import STATUS_MARKER

# The pytest summary line, e.g. "1 failed, 30 passed, 2 warnings in 0.03s". Anchored on
# "in <float>s" and tolerant of pytest's "===" decorations and leading tool output.
PYTEST_SUMMARY_LINE = re.compile(r"^(?P<line>.*\bin [\d.]+s)", re.M)
PYTEST_COUNTS = re.compile(r"(\d+) (passed|failed|errors?)\b")

# Directories that never count as "the project" when hashing the working tree.
HASH_SKIP_DIRS = frozenset({".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
                            ".mypy_cache", ".ruff_cache", "dist", "build", ".tox", ".eggs", "traces"})


def parse_pytest_summary(output: str) -> tuple[int, int, int] | None:
    """(passed, failed, errors) from the last pytest summary line, or None if there is none."""
    matches = list(PYTEST_SUMMARY_LINE.finditer(output))
    if not matches:
        return None
    counts = {"passed": 0, "failed": 0, "errors": 0}
    for number, keyword in PYTEST_COUNTS.findall(matches[-1].group("line")):
        counts["errors" if keyword.startswith("error") else keyword] = int(number)
    return counts["passed"], counts["failed"], counts["errors"]


class VerificationTracker:
    """Call `before_test_run()` right before a test command executes and `after_test_run()`
    with its output. A tree hash ties the result to the exact code that produced it."""

    def __init__(self, workdir: Path, test_command: str | None):
        self.workdir = workdir
        self.test_command = test_command
        self.last_result: dict[str, Any] | None = None   # {passed, failed, errors, green, turn}
        self.last_green_hash: str | None = None
        self.last_green_turn: int | None = None
        self.runs = 0
        self._pending_hash: str | None = None            # the tree as it was when the tests started
        self._pending_turn: int | None = None

    # --- recognising the command ------------------------------------------

    def is_test_command(self, tool: str, arguments: dict[str, Any]) -> bool:
        """The configured command, spellt the way a model normally spells it: any name or
        path that resolves to the configured interpreter, a leading `cd <workdir> &&`,
        and output trimming such as `2>&1 | tail -5`. Anything that would change what is
        tested — extra pytest arguments, other commands in the chain — does not count."""
        if not self.test_command or tool != "bash" or set(arguments) != {"command"}:
            return False
        command = arguments["command"]
        if not isinstance(command, str):
            return False
        canonical = shlex.split(self.test_command)
        return self._test_invocation(command, canonical) == canonical

    def _test_invocation(self, command: str, canonical: list[str]) -> list[str] | None:
        """The command reduced to `[configured interpreter, *its arguments]`, or None."""
        try:
            tokens = shlex.split(command, posix=True)
        except ValueError:
            return None
        while len(tokens) >= 3 and tokens[0] == "cd" and tokens[2] in ("&&", ";"):
            directory = Path(tokens[1]).expanduser()
            if (directory if directory.is_absolute() else self.workdir / directory).resolve() != self.workdir:
                return None
            tokens = tokens[3:]
        tokens = [token for token in tokens if token not in ("2>&1", "2>/dev/null", ">/dev/null")]
        if "|" in tokens:
            bar = tokens.index("|")
            tokens, trimmer = tokens[:bar], tokens[bar + 1:]
            if not self._is_trimmer(trimmer):
                return None
        if not tokens or any(token in ("&&", ";", "|", "||") for token in tokens):
            return None
        if not self._same_interpreter(tokens[0], canonical[0]):
            return None
        return [canonical[0], *tokens[1:]]

    @staticmethod
    def _is_trimmer(tokens: list[str]) -> bool:
        """`| tail -5`, `| head -n 20`, `| tail`: they only shorten what is shown."""
        if not tokens or tokens[0] not in ("tail", "head"):
            return False
        rest = tokens[2:] if len(tokens) >= 2 and tokens[1] == "-n" else tokens[1:]
        return not rest or (len(rest) == 1 and re.fullmatch(r"-?\d+", rest[0]))

    @staticmethod
    def _same_interpreter(token: str, configured: str) -> bool:
        """`python`, `python3` or another path: all the same program as the configured one."""

        def real(name: str) -> Path | None:
            found = shutil.which(name)
            return Path(found).resolve() if found else None

        wanted = real(configured)
        return bool(wanted and real(token) == wanted)

    # --- the tree ----------------------------------------------------------

    def tree_hash(self) -> str:
        digest = hashlib.sha256()
        for path in sorted(self.workdir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.workdir)
            if any(part in HASH_SKIP_DIRS for part in rel.parts) or path.name == ".DS_Store":
                continue
            digest.update(str(rel).replace("\\", "/").encode())
            digest.update(b"\0")
            try:
                digest.update(hashlib.sha256(path.read_bytes()).digest())
            except OSError:
                digest.update(b"<unreadable>")
            digest.update(b"\0")
        return digest.hexdigest()

    # --- lifecycle ---------------------------------------------------------

    def before_test_run(self, turn: int) -> None:
        self._pending_hash = self.tree_hash()
        self._pending_turn = turn

    def after_test_run(self, output: str, exit_code: int | None = None) -> dict[str, Any]:
        summary = parse_pytest_summary(output)
        if summary is None:
            # make test / other runners: trust the exit code only.
            passed = failed = errors = None
            green = exit_code == 0 and not re.search(r"\bpytest\b", self.test_command or "")
        else:
            passed, failed, errors = summary
            green = exit_code == 0 and failed == 0 and errors == 0 and passed > 0
        self.runs += 1
        self.last_result = {"passed": passed, "failed": failed, "errors": errors, "green": green,
                            "turn": self._pending_turn, "exit_code": exit_code}
        if green:
            self.last_green_hash = self._pending_hash
            self.last_green_turn = self._pending_turn
        return self.last_result

    def is_verified(self) -> bool:
        """True iff the last test run was green AND the tree is exactly as it was then."""
        if not self.last_result or not self.last_result["green"] or self.last_green_hash is None:
            return False
        return self.tree_hash() == self.last_green_hash

    def status_line(self, next_step: str = "") -> str:
        """One line for the top of the task message: what the tests said, whether the tree
        moved since, and the next step the last summary named."""
        result = self.last_result
        if not result:
            tests = "tests: not run yet"
        elif result["green"]:
            outcome = "command passed" if result["passed"] is None else f"{result['passed']} passed"
            tests = f"tests: {outcome} (turn {result['turn']})"
        else:
            parts = []
            if result["failed"]:
                parts.append(f"{result['failed']} failed")
            if result["errors"]:
                parts.append(f"{result['errors']} errors")
            if result["passed"]:
                parts.insert(0, f"{result['passed']} passed")
            tests = "tests: not verified: " + (", ".join(parts) or "no passing result") + f" (turn {result['turn']})"
        if result and result["green"]:
            changed = "no" if self.is_verified() else "YES — re-run tests before finishing"
        else:
            changed = "n/a"
        line = f"{STATUS_MARKER} {tests} | code changed since: {changed}"
        if next_step:
            line += f" | next: {next_step}"
        return line
