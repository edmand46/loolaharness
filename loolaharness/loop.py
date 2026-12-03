"""The turn loop: ask the model, run its tool calls, decide whether it is done.

Three things make "done" trustworthy. A reply cut off at max_tokens is not finished — the
model is asked to continue. A finish without a green test run on the current tree is not
accepted either — the harness runs the tests itself and hands the output back. And before
every request the history is compacted if it no longer fits the window.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from loolaharness.compaction import Compactor
from loolaharness.config import Config
from loolaharness.llm import ContextOverflow, LLMClient, Reply, assistant_message, tool_message, user_message
from loolaharness.prompts import TESTS_FAILED_NOTICE, TREE_CHANGED_NOTICE, TRUNCATION_NOTICE, system_prompt
from loolaharness.reporting import Metrics, Reporter
from loolaharness.text import clip_text
from loolaharness.tools import Toolbox
from loolaharness.verification import VerificationTracker


class Agent:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.workdir = cfg.workdir
        self.messages: list[dict[str, Any]] = []
        self._task_message = ""
        self.finished = False
        self.started_at = 0.0
        self._truncation_prompts = 0
        self._final_test_runs = 0
        self.verify = VerificationTracker(cfg.workdir, (os.getenv("TEST_COMMAND") or "").strip() or None)
        self.report = Reporter(cfg)
        self.llm = LLMClient(cfg, self.report)
        self.tools = Toolbox(cfg, self.verify, self.report)
        self.compactor = Compactor(cfg, self.llm, self.verify, self.report)

    @property
    def metrics(self) -> Metrics:
        return self.report.metrics

    @property
    def trace_path(self) -> Path:
        return self.report.trace.path

    # --- the loop -------------------------------------------------------------

    def run(self, task: str) -> str:
        """Run the task to the end; returns "finished", "max_turns" or "error"."""
        self._task_message = task
        self.messages = [{"role": "system", "content": system_prompt(self.workdir, self.tools.deferred())},
                         user_message(task)]
        self.started_at = time.monotonic()
        self.report.run_start(task, sorted(self.tools.skills))
        status = "max_turns"
        try:
            for turn in range(1, self.cfg.max_turns + 1):
                self.metrics.turns = turn
                self.report.turn_banner(turn, self.compactor.estimate(self.messages, self.tools.schemas()))
                self.messages = self.compactor.maybe_compact(self.messages, task=task, turn=turn,
                                                             schemas=self.tools.schemas())
                if self._handle_reply(turn, self._call_turn()):
                    status = "finished"
                    break
            else:
                self.report.max_turns_reached()
        except Exception as exc:
            status = "error"
            self.report.error(exc)
        finally:
            self._finish(status)
        return status

    def _call_turn(self) -> Reply:
        """One request. A provider that reports an overflow gets one compacted retry."""
        overflow_retry = False
        while True:
            schemas = self.tools.schemas()
            estimated = self.compactor.estimate(self.messages, schemas)
            self.metrics.estimated_context_max = max(self.metrics.estimated_context_max, estimated)
            try:
                with self.report.status(f"model · turn {self.metrics.turns}"):
                    reply = self.llm.complete(self.messages, schemas, self.cfg.max_output_tokens, "main")
                self.compactor.anchor(reply.usage, len(self.messages), schemas)
                return reply
            except ContextOverflow:
                if self.cfg.compaction != "on" or overflow_retry:
                    raise
                self.report.context_overflow()
                self._compact(force=True)
                overflow_retry = True

    def _handle_reply(self, turn: int, reply: Reply) -> bool:
        """Act on one reply; returns True when the run is over."""
        content, tool_calls = reply.content, reply.tool_calls
        self.report.assistant_text(content)
        if not tool_calls:
            if reply.usage.finish_reason == "length" and self._handle_truncation(turn, content):
                return False
            if self._final_verify(turn, content):
                return False
            self.report.finish_line(content)
            self.report.finished(self._verification())
            return True
        self.messages.append(assistant_message(content or None, tool_calls))
        for tool_call in tool_calls:
            self.metrics.tool_calls += 1
            name = tool_call["function"]["name"]
            raw_arguments = tool_call["function"].get("arguments") or "{}"
            label = self.report.tool_call(name, raw_arguments)
            with self.report.status(label):
                result = self._execute(name, raw_arguments, turn)
            self.report.tool_done(turn, name, raw_arguments, result)
            self.messages.append(tool_message(tool_call["id"], result))
        return False

    def _execute(self, name: str, raw_arguments: str, turn: int) -> str:
        try:
            arguments = json.loads(raw_arguments)
        except json.JSONDecodeError as exc:
            return f"Error: invalid tool arguments JSON: {exc}"
        if not isinstance(arguments, dict):
            return f"Error: tool arguments must be a JSON object, got {type(arguments).__name__}"
        return self.tools.dispatch(name, arguments, turn)

    def _verification(self) -> str:
        """The suffix of the finish banner: what the harness knows about the tree."""
        if not self.verify.test_command:
            return ""
        return " — verified" if self.verify.is_verified() else " — NOT verified"

    def _finish(self, status: str) -> None:
        if self.finished:
            return
        self.finished = True
        elapsed = round(time.monotonic() - self.started_at, 2) if self.started_at else 0.0
        self.report.run_summary(status, test_runs=self.verify.runs, verified_at_finish=self.verify.is_verified(),
                                elapsed_s=elapsed, test_command=self.verify.test_command)

    # --- when the reply is not an answer --------------------------------------

    def _handle_truncation(self, turn: int, content: str) -> bool:
        """A reply that hit max_tokens without a tool call is NOT a finished answer.
        Nudge the model to continue; give up after max_truncation_prompts nudges."""
        if self._truncation_prompts >= self.cfg.max_truncation_prompts:
            return False
        self._truncation_prompts += 1
        self.metrics.truncated_replies += 1
        self.report.truncation(turn, self._truncation_prompts, content)
        self.messages.append(assistant_message(content or "(empty)"))
        self.messages.append(user_message(TRUNCATION_NOTICE))
        return True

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
        self.metrics.final_test_reruns += 1
        stale = bool(self.verify.last_result and self.verify.last_result["green"])
        self.report.final_test_rerun(stale=stale, command=self.verify.test_command, attempt=self._final_test_runs)
        with self.report.status(f"tests · {self.verify.test_command}"):
            outcome, output = self.tools.run_test_command(turn)
        self.report.final_test_run(turn, self._final_test_runs, outcome)
        if stale:
            self.metrics.stale_finishes_avoided += 1
        if self.verify.is_verified():
            self.report.final_test_passed()
            return False
        notice = TREE_CHANGED_NOTICE if outcome["green"] else TESTS_FAILED_NOTICE
        self.report.final_test_notice(notice)
        self.messages.append(assistant_message(content or "(finish attempt)"))
        self.messages.append(user_message(notice + "\n\n" + clip_text(output, 6000)))
        return True

    # --- compaction ------------------------------------------------------------

    def _compact(self, force: bool = False) -> None:
        """Replace the history with its compacted form (see Compactor)."""
        self.messages = self.compactor.compact(self.messages, task=self._task_message, turn=self.metrics.turns,
                                               schemas=self.tools.schemas(), force=force)
