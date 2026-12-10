"""What the harness tells the outside world: the console, the JSONL trace and the token
counters. One method per happening, so the console line and the trace record of the same
fact are written side by side and cannot drift apart. Nothing else prints or writes the
trace. This class decides what is said and when; the words and the layout of the console
come from `layout.py`.

The trace is a contract. `benchmarks/analyze_compaction.py` reads the `compaction` and
`tool` events, `benchmarks/run.py` parses the last stdout line `RUN_SUMMARY {json}`, and
test_contract.py holds both against a recorded run.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.text import Text

from loolaharness import layout
from loolaharness.config import Config
from loolaharness.text import clip_text

if TYPE_CHECKING:
    from loolaharness.llm import Usage


@dataclass
class Metrics:
    """Counters of one run. Every field appears in the run summary under the same name."""
    turns: int = 0
    llm_calls: int = 0
    tool_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    compaction_calls: int = 0
    compaction_prompt_tokens: int = 0
    compaction_completion_tokens: int = 0
    compaction_reasoning_tokens: int = 0
    summarizer_calls: int = 0
    summary_length_retries: int = 0
    summary_fallbacks: int = 0
    summary_tool_call_replies: int = 0
    unloaded_tool_calls: int = 0
    truncated_replies: int = 0
    final_test_reruns: int = 0
    stale_finishes_avoided: int = 0
    estimated_context_max: int = 0

    def add(self, usage: Usage, purpose: str) -> None:
        """Count one request. Summary requests are also counted separately, so the cost of
        compaction can be read on its own."""
        self.llm_calls += 1
        self.prompt_tokens += usage.prompt_tokens
        self.completion_tokens += usage.completion_tokens
        self.cached_tokens += usage.cached_tokens
        self.reasoning_tokens += usage.reasoning_tokens
        if purpose == "compaction":
            self.compaction_prompt_tokens += usage.prompt_tokens
            self.compaction_completion_tokens += usage.completion_tokens
            self.compaction_reasoning_tokens += usage.reasoning_tokens


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Tracer:
    """Appends one JSON object per line to `traces/<utc>-<tools>-<compaction>-<pid>.jsonl`."""

    def __init__(self, trace_dir: Path, tools: str, compaction: str):
        trace_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.path = trace_dir / f"{stamp}-{tools}-{compaction}-{os.getpid()}.jsonl"

    def emit(self, event: dict[str, Any]) -> None:
        record = {"ts": utc_now(), **event}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


class Reporter:
    """Console, trace and counters of one run."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.metrics = Metrics()
        self.trace = Tracer(cfg.trace_dir, cfg.tools, cfg.compaction)
        self.console = layout.make_console()
        self.threshold = int(cfg.context_window * cfg.compact_at) if cfg.compaction == "on" else None

    # --- the console ---------------------------------------------------------

    def line(self, text: str = "", style: str | None = None) -> None:
        self.console.print(text, style=style, soft_wrap=True)

    def lines(self, lines: list[Text]) -> None:
        for line in lines:
            self.console.print(line, soft_wrap=True)

    @contextmanager
    def status(self, label: str):
        """A spinner, the label and the elapsed time while the harness waits for the model
        or a command. Only in a terminal: a pipe gets nothing, so logs stay readable."""
        if not self.console.is_terminal:
            yield
            return
        with Progress(SpinnerColumn(), TextColumn("{task.description}", markup=False, style="dim"),
                      TimeElapsedColumn(), console=self.console, transient=True) as progress:
            progress.add_task(label, total=None)
            yield

    # --- run level -----------------------------------------------------------

    def run_start(self, task: str, skills: list[str]) -> None:
        cfg = self.cfg
        self.trace.emit({"event": "run_start", "task": task, "model": cfg.model,
                         "tools_mode": cfg.tools, "compaction_mode": cfg.compaction,
                         "workdir": str(cfg.workdir), "context_window": cfg.context_window,
                         "compact_at": cfg.compact_at, "max_turns": cfg.max_turns, "skills": skills})
        self.lines(layout.run_header(model=cfg.model, tools=cfg.tools, compaction=cfg.compaction,
                                     window=cfg.context_window, compact_at=cfg.compact_at, task=task,
                                     workdir=str(cfg.workdir)))

    def turn_banner(self, turn: int, estimated: int) -> None:
        self.line()
        self.lines([layout.turn_header(turn, estimated, self.cfg.context_window, self.threshold)])

    def assistant_text(self, content: str) -> None:
        if content:
            self.line(f"🤖 {content}")

    def finish_line(self, content: str) -> None:
        # A note when the last reply had no text, an empty line otherwise — as the first
        # versions printed it; the console is compared with a recorded run.
        self.line("(no text output)" if not content else "")

    def finished(self, verification: str) -> None:
        """`verification` is "", " — verified" or " — NOT verified"."""
        text = Text("✅ Agent finished", style="bold green")
        if verification:
            text.append(verification, style="red" if "NOT" in verification else "green")
        self.console.print(text, soft_wrap=True)

    def max_turns_reached(self) -> None:
        self.line(f"\n⚠️  Max turns ({self.cfg.max_turns}) reached. Stopping.", style="yellow")

    def error(self, exc: Exception) -> None:
        self.line(f"\n❌ {exc}", style="red")

    def run_summary(self, status: str, *, test_runs: int, verified_at_finish: bool,
                    elapsed_s: float, test_command: str | None = None) -> None:
        """Write the last trace record, the result block and the last stdout line,
        `RUN_SUMMARY {json}`."""
        m, cfg = self.metrics, self.cfg
        summary = {
            "event": "run_summary",
            "status": status,
            "model": cfg.model,
            "tools_mode": cfg.tools,
            "compaction_mode": cfg.compaction,
            "turns": m.turns,
            "llm_calls": m.llm_calls,
            "tool_calls": m.tool_calls,
            "prompt_tokens": m.prompt_tokens,
            "completion_tokens": m.completion_tokens,
            "cached_tokens": m.cached_tokens,
            "reasoning_tokens": m.reasoning_tokens,
            "total_tokens": m.prompt_tokens + m.completion_tokens,
            "compaction_calls": m.compaction_calls,
            "compaction_prompt_tokens": m.compaction_prompt_tokens,
            "compaction_completion_tokens": m.compaction_completion_tokens,
            "compaction_reasoning_tokens": m.compaction_reasoning_tokens,
            "summarizer_calls": m.summarizer_calls,
            "summary_length_retries": m.summary_length_retries,
            "summary_fallbacks": m.summary_fallbacks,
            "summary_tool_call_replies": m.summary_tool_call_replies,
            "test_runs": test_runs,
            "final_test_reruns": m.final_test_reruns,
            "stale_finishes_avoided": m.stale_finishes_avoided,
            "verified_at_finish": verified_at_finish,
            "unloaded_tool_calls": m.unloaded_tool_calls,
            "truncated_replies": m.truncated_replies,
            "estimated_context_max": m.estimated_context_max,
            "elapsed_s": elapsed_s,
            "trace_file": str(self.trace.path),
        }
        self.trace.emit(summary)
        self.line()
        self.lines(layout.result_block(summary, test_command))
        self.line("RUN_SUMMARY " + json.dumps(summary, ensure_ascii=False))

    # --- the model -----------------------------------------------------------

    def llm_call(self, *, purpose: str, turn: int, usage: Usage, thinking: str,
                 tools_exposed: list[str], latency_ms: int) -> None:
        self.metrics.add(usage, purpose)
        self.trace.emit({"event": "llm", "purpose": purpose, "turn": turn,
                         "prompt_tokens": usage.prompt_tokens, "completion_tokens": usage.completion_tokens,
                         "reasoning_tokens": usage.reasoning_tokens, "thinking": thinking,
                         "tools_exposed": tools_exposed, "finish_reason": usage.finish_reason,
                         "latency_ms": latency_ms})

    def thinking_rejected(self) -> None:
        self.line("ℹ️  Provider does not accept `thinking`; summaries use the model's default reasoning.")

    def truncation(self, turn: int, nudge: int, content: str) -> None:
        self.line(f"✂️  Reply truncated at max_tokens ({self.cfg.max_output_tokens}) — asking the model to "
                  f"continue ({nudge}/{self.cfg.max_truncation_prompts})")
        self.trace.emit({"event": "truncation", "turn": turn, "nudge": nudge, "content_chars": len(content)})

    # --- compaction ----------------------------------------------------------

    def compaction_due(self, estimated: int, threshold: float) -> None:
        self.line(f"🗜  context at ~{layout.thousands(estimated)} tokens "
                  f"(limit {layout.thousands(round(threshold))}) — compacting")

    def compaction_cooldown(self, estimated: int, threshold: float, turns_left: int) -> None:
        self.line(f"🗜  context at ~{layout.thousands(estimated)} tokens (limit {layout.thousands(round(threshold))}) "
                  f"— cooldown, {turns_left} turn(s) left")

    def context_overflow(self) -> None:
        self.line("⚠️  Provider reported context overflow — compacting and retrying", style="yellow")

    def compaction(self, event: dict[str, Any]) -> None:
        self.trace.emit(event)
        self.line(f"🗜  compaction {layout.thousands(event['est_before'])} → {layout.thousands(event['est_after'])} "
                  f"tokens · target {layout.thousands(event['target_tokens'])} · {event['reason']}")

    def summary_attempt(self, turn: int, attempt: int, label: str, finish: str | None, budget: int,
                        content: str, rejected: bool) -> None:
        event = {"event": "summary_attempt", "turn": turn, "attempt": attempt, "prompt": label,
                 "finish_reason": finish, "max_tokens": budget, "content_chars": len(content),
                 "head": clip_text(content, 300)}
        self.trace.emit({**event, "rejection": "tool_call"} if rejected else event)

    def summary_failed(self, attempt: int, exc: Exception) -> None:
        self.line(f"⚠️  Summary attempt {attempt} failed ({str(exc)[:200]})", style="yellow")

    def summary_was_tool_call(self, attempt: int, other: str) -> None:
        self.line(f"⚠️  Summary attempt {attempt} is a tool invocation, not a summary — "
                  f"retrying with the {other} prompt", style="yellow")

    def summary_was_tool_call_again(self) -> None:
        self.line("⚠️  Summary attempt 2 is a tool invocation too. Keeping the previous context.", style="yellow")

    def summary_cut(self, attempt: int, label: str, budget: int, other: str | None) -> None:
        retry = f" — retrying with the {other} prompt" if other else " — falling back to elide"
        self.line(f"✂️  Summary attempt {attempt} ({label}) cut off at max_tokens={budget}{retry}")

    def summary_empty(self, attempt: int, finish: str | None) -> None:
        self.line(f"⚠️  Summary attempt {attempt} came back empty (finish_reason={finish})", style="yellow")

    # --- tools and tests -----------------------------------------------------

    def tool_call(self, name: str, raw_arguments: str) -> str:
        """Print the call; returns the label for the status line while the tool runs."""
        lines, label = layout.tool_call(name, raw_arguments)
        self.lines(lines)
        return label

    def tool_done(self, turn: int, name: str, raw_arguments: str, result: str) -> None:
        self.lines(layout.tool_result(result))
        self.trace.emit({"event": "tool", "turn": turn, "name": name,
                         "arguments": clip_text(raw_arguments, 2000), "result_chars": len(result)})

    def test_run(self, outcome: dict[str, Any]) -> None:
        self.trace.emit({"event": "test_run", **outcome})

    def final_test_rerun(self, *, stale: bool, command: str, attempt: int) -> None:
        reason = "Code changed since the last green test run" if stale else "Tests not green yet"
        self.line(f"🔁  {reason} — re-running `{command}` ({attempt}/{self.cfg.max_final_test_runs})")

    def final_test_run(self, turn: int, attempt: int, outcome: dict[str, Any]) -> None:
        self.trace.emit({"event": "final_test_run", "turn": turn, "attempt": attempt, **outcome})

    def final_test_passed(self) -> None:
        self.line("   → Test command passed on the current tree.")

    def final_test_notice(self, notice: str) -> None:
        self.line(f"   → {notice}")
