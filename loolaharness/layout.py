"""The look of the console: pure functions that turn what happened into lines of `Text`.

Every line is built here, so a terminal, a pipe and `benchmarks/runs/<run>/<mode>/console.log`
all carry the same words in the same order; the styles colour them only where rich has a
terminal. Nothing here depends on the terminal width — otherwise the golden console in
test_contract.py would change from one shell to the next.
"""
from __future__ import annotations

import json
import sys
from typing import Any

from rich.console import Console
from rich.text import Text

from loolaharness.text import truncate_line

COMMAND_LINES = 4       # lines of a shell command shown before the count of the rest
RESULT_LINES = 8        # lines of a tool result shown before the count of the rest
LINE_CHARS = 200        # a line longer than this is cut with an ellipsis
LABEL_CHARS = 60        # a tool argument or a status label shown up to this many characters
HEADER_WIDTH = 72       # the turn header: the rule on the left, the context gauge on the right
GAUGE_BLOCKS = 10


def make_console() -> Console:
    """Colour only when stdout is a terminal, never a wrap, and no markup or emoji codes in
    what it prints: the text belongs to the model and the tools, brackets included."""
    try:
        terminal = sys.stdout.isatty()
    except (AttributeError, ValueError):
        terminal = False
    return Console(force_terminal=terminal, soft_wrap=True, markup=False, highlight=False, emoji=False)


def thousands(n: int) -> str:
    """36059 -> "36 059"."""
    return f"{n:,}".replace(",", " ")


def first_line(text: str) -> str:
    return text.splitlines()[0] if text.strip() else ""


def count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


# --- the run and the turn -----------------------------------------------------------------

def run_header(*, model: str, tools: str, compaction: str, window: int, compact_at: float,
               task: str, workdir: str) -> list[Text]:
    """Who is running, on what and where — the things that do not change within a run."""
    limit = f"window {thousands(window)}"
    if compaction == "on":
        limit += f" · compact at {thousands(round(window * compact_at))}"
    return [Text("loolaharness", style="bold")
            + Text(f" · {model} · tools {tools} · compaction {compaction} · {limit}", style="dim"),
            Text("task     ", style="dim") + Text(truncate_line(first_line(task), LINE_CHARS)),
            Text("workdir  ", style="dim") + Text(workdir)]


def turn_header(turn: int, estimated: int, window: int, threshold: int | None) -> Text:
    """`── turn 4 ────────── ctx ▮▮▮▮▮│▯▯▯▯▯ 3 266 / 6 000`: the context estimate over the
    window, with a tick where compaction starts."""
    left = Text("── turn ", style="dim") + Text(str(turn), style="bold") + Text(" ", style="dim")
    right = (Text(" ctx ", style="dim") + gauge(estimated, window, threshold)
             + Text(f" {thousands(estimated)} / {thousands(window)}", style="dim"))
    rule = "─" * max(4, HEADER_WIDTH - len(left.plain) - len(right.plain))
    return left + Text(rule, style="dim") + right


def gauge(estimated: int, window: int, threshold: int | None) -> Text:
    """Ten blocks of the window, filled to the estimate. The tick marks the compaction
    threshold for as long as the fill has not reached it."""
    filled = min(GAUGE_BLOCKS, estimated * GAUGE_BLOCKS // max(window, 1))
    blocks = ["▮"] * filled + ["▯"] * (GAUGE_BLOCKS - filled)
    if threshold and 0 < threshold < window:
        tick = min(GAUGE_BLOCKS - 1, threshold * GAUGE_BLOCKS // window)
        if tick >= filled:
            blocks[tick] = "│"
    return Text("".join(blocks), style="yellow" if threshold and estimated >= threshold else "green")


# --- tools --------------------------------------------------------------------------------

def tool_call(name: str, raw_arguments: str) -> tuple[list[Text], str]:
    """The call as a person reads it, and the label for the status line while it runs. A
    shell command keeps its own line breaks; any other tool is `name(key=value, …)`."""
    try:
        arguments = json.loads(raw_arguments) if raw_arguments.strip() else {}
    except json.JSONDecodeError:
        arguments = None
    if not isinstance(arguments, dict):
        return [quoted(name, truncate_line(raw_arguments, LINE_CHARS))], name
    if name == "bash" and isinstance(arguments.get("command"), str):
        command = arguments["command"]
        return (first_lines(command, COMMAND_LINES, "$ "),
                f"bash · {truncate_line(first_line(command), LABEL_CHARS)}")
    pairs = ", ".join(f"{key}={short(value)}" for key, value in arguments.items())
    return [quoted(name, truncate_line(pairs, LINE_CHARS))], name


def quoted(name: str, arguments: str) -> Text:
    return Text(f"{name}(", style="cyan") + Text(arguments) + Text(")", style="cyan")


def short(value: Any) -> str:
    """An argument as Python prints it, cut to LABEL_CHARS."""
    if isinstance(value, str):
        return repr(truncate_line(value, LABEL_CHARS))
    return truncate_line(repr(value), LABEL_CHARS)


def first_lines(text: str, limit: int, first: str = "  ", rest: str = "  ") -> list[Text]:
    """The first `limit` lines of `text`, each cut to LINE_CHARS, then a count of the rest."""
    lines = text.rstrip("\n").split("\n") if text.strip() else []
    shown = [Text(((first if index == 0 else rest) + truncate_line(line, LINE_CHARS)) if line else "")
             for index, line in enumerate(lines[:limit])]
    if len(lines) > limit:
        shown.append(Text(rest + f"… {count(len(lines) - limit, 'more line')}", style="dim"))
    return shown


def tool_result(result: str) -> list[Text]:
    """What the tool returned. A shell command gets a status line with its exit code and
    size; the body is the first lines of the output, then a count of the rest."""
    first, newline, body = result.partition("\n")
    if newline and first.startswith("Exit code: "):
        code = first[len("Exit code: "):].strip()
        lines = body.rstrip("\n").split("\n") if body.strip() else []
        status = f"exit {code} · {thousands(len(result))} chars · "
        status += (f"first {RESULT_LINES} of {count(len(lines), 'line')}" if len(lines) > RESULT_LINES
                   else count(len(lines), "line"))
        return [Text("  " + status, style="green" if code == "0" else "red")] + first_lines(body, RESULT_LINES)
    if newline and first.startswith("Error"):
        return [Text("  " + truncate_line(first, LINE_CHARS), style="red")] + first_lines(body, RESULT_LINES)
    return first_lines(result, RESULT_LINES)


# --- the end of the run -------------------------------------------------------------------

def result_block(summary: dict[str, Any], test_command: str | None) -> list[Text]:
    """The run in six lines for the person; the machine reads RUN_SUMMARY under it."""
    state = summary["status"]
    if test_command:
        state += " · " + ("verified" if summary["verified_at_finish"] else "NOT verified")
    compaction = summary["compaction_prompt_tokens"] + summary["compaction_completion_tokens"]
    rows = [("status", f"{state} · {summary['elapsed_s']}s"),
            ("turns", f"{summary['turns']} · tool calls {summary['tool_calls']}"
                      f" · compactions {summary['compaction_calls']}"),
            ("tokens", f"{thousands(summary['prompt_tokens'])} in / {thousands(summary['completion_tokens'])} out"
                       f" · {thousands(compaction)} on compaction"),
            ("cache", cache_share(summary["cached_tokens"], summary["prompt_tokens"])),
            ("tests", test_command),
            ("trace", summary["trace_file"])]
    return [Text("result", style="bold")] + [Text(f"  {name:<8}", style="dim") + Text(value)
                                               for name, value in rows if value]


def cache_share(cached: int, prompt: int) -> str:
    return f"{round(100 * cached / prompt)}% of the prompt tokens" if prompt else "not reported"
