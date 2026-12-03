"""Context compaction: keep the request inside the window without losing what the model
has not read yet.

The estimate anchors on the last `usage.prompt_tokens` the provider reported and adds
chars/4 for everything appended since. When it reaches the threshold, older whole turns are
replaced by a summary the model writes itself. The newest turn — the model's own request
for output it has not seen — is never touched; only a provider that has already refused the
request may cost it, and only when it cannot fit in the window on its own. `target` is
best-effort: the trace says honestly whether it was met, and why not.

A compaction that finds nothing to summarise still starts the cooldown, otherwise a
request that stays large is compacted again on every turn.
"""
from __future__ import annotations

import json
from typing import Any

from loolaharness.config import Config
from loolaharness.llm import ContextOverflow, LLMClient, LLMError, Usage, user_message
from loolaharness.prompts import SUMMARY_CALL_MARKUP, SUMMARY_MARKER, SUMMARY_PROMPTS, next_step_hint
from loolaharness.reporting import Reporter
from loolaharness.text import clip_text, estimate_messages, estimate_tokens, truncate_line
from loolaharness.verification import VerificationTracker


def last_turn_start(messages: list[dict[str, Any]]) -> int:
    """Index of the assistant message that opens the newest turn."""
    for index in range(len(messages) - 1, 1, -1):
        if messages[index].get("role") == "assistant":
            return index
    return len(messages)


def recent_cut(messages: list[dict[str, Any]], available: int, preferred: int) -> int:
    """The index where a contiguous suffix of whole turns begins, every turn fitting in
    `available` and the suffix staying near `preferred`. The caller passes at least the
    size of the newest turn, so that one always survives."""
    cut = len(messages)
    used = 0
    for start in range(cut - 1, 1, -1):
        if messages[start]["role"] != "assistant":
            continue
        size = estimate_messages(messages[start:cut])
        # Prefer the last turn even above the tail ratio, but never above the request budget.
        if used + size > available or (used and used + size > preferred):
            break
        used += size
        cut = start
    return cut


def elide_tool_results(messages: list[dict[str, Any]], start: int, end: int) -> int:
    """Replace long tool results in `messages[start:end]` by a head-and-tail stub, in
    place. Returns how many were elided."""
    count = 0
    for message in messages[start:end]:
        if message.get("role") != "tool":
            continue
        content = str(message.get("content") or "")
        if content.startswith("[tool result elided"):
            continue
        head = content[:300]
        tail = content[-200:] if len(content) > 500 else ""
        shortened = f"[tool result elided: {len(content)} chars]\n{head}" + (f"\n...\n{tail}" if tail else "")
        if len(shortened) < len(content):
            message["content"] = shortened
            count += 1
    return count


def flatten(messages: list[dict[str, Any]]) -> str:
    """The history as plain text, the way the summariser reads it."""
    parts: list[str] = []
    for message in messages:
        role = message.get("role")
        if role == "assistant":
            if message.get("content"):
                parts.append(f"ASSISTANT: {message['content']}")
            for tool_call in message.get("tool_calls") or []:
                function = tool_call.get("function") or {}
                parts.append(f"TOOL CALL {function.get('name')}: {function.get('arguments')}")
        elif role == "tool":
            # Keep whole source documents (SPEC, README) for the summariser: they are the
            # facts that must survive compaction. Long command output is still trimmed.
            parts.append(f"TOOL RESULT: {str(message.get('content'))[:8000]}")
        else:
            parts.append(f"{str(role).upper()}: {message.get('content')}")
    return "\n".join(parts)


def summary_budget(window: int) -> int:
    """Tokens of the window a summary may fill."""
    return max(1024, min(1500, int(window * 0.08)))


class Compactor:
    """Estimates the request and compacts the history through the model."""

    def __init__(self, cfg: Config, llm: LLMClient, verify: VerificationTracker, report: Reporter):
        self.cfg = cfg
        self.llm = llm
        self.verify = verify
        self.report = report
        self.last_compaction_turn = 0
        self.preferred_prompt = 0        # index into SUMMARY_PROMPTS: the one that last fitted
        # The estimate's anchor: the last prompt_tokens the provider reported, with the size
        # of history and schemas that request carried.
        self.prompt_tokens: int | None = None
        self.anchored_messages = 0
        self.anchored_schema_tokens = 0

    # --- estimating ----------------------------------------------------------

    def estimate(self, messages: list[dict[str, Any]], schemas: list[dict[str, Any]]) -> int:
        schema_tokens = estimate_tokens(json.dumps(schemas))
        if self.prompt_tokens is None:
            return estimate_messages(messages) + schema_tokens
        return (self.prompt_tokens + estimate_messages(messages[self.anchored_messages:])
                + max(0, schema_tokens - self.anchored_schema_tokens))

    def anchor(self, usage: Usage, message_count: int, schemas: list[dict[str, Any]]) -> None:
        """Record what the provider counted after a main-loop request. A provider that
        reports no usage leaves the estimate on chars/4."""
        self.prompt_tokens = usage.prompt_tokens or None
        self.anchored_messages = message_count
        self.anchored_schema_tokens = estimate_tokens(json.dumps(schemas))

    def reset_anchor(self, messages: list[dict[str, Any]], schemas: list[dict[str, Any]]) -> None:
        self.prompt_tokens = None
        self.anchored_messages = len(messages)
        self.anchored_schema_tokens = estimate_tokens(json.dumps(schemas))

    # --- deciding ---------------------------------------------------------------

    def maybe_compact(self, messages: list[dict[str, Any]], *, task: str, turn: int,
                      schemas: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Compact before a request if the estimate reached the threshold and the cooldown
        allows it. Returns the history to continue with: the same list when nothing was done."""
        if self.cfg.compaction != "on":
            return messages
        threshold = self.cfg.context_window * self.cfg.compact_at
        estimated = self.estimate(messages, schemas)
        if estimated < threshold:
            return messages
        turns_since = turn - self.last_compaction_turn
        if self.last_compaction_turn and turns_since < self.cfg.compact_min_turns:
            # Cooldown: a compaction that leaves us near the threshold must not fire again
            # every single turn — otherwise the summariser outspends the task.
            self.report.compaction_cooldown(estimated, threshold, self.cfg.compact_min_turns - turns_since)
            return messages
        self.report.compaction_due(estimated, threshold)
        return self.compact(messages, task=task, turn=turn, schemas=schemas)

    def compact(self, messages: list[dict[str, Any]], *, task: str, turn: int,
                schemas: list[dict[str, Any]], force: bool = False) -> list[dict[str, Any]]:
        """The history with its older turns replaced by a summary — or, when no summary can
        be had, with their tool results elided. `task` is the user's request, re-attached
        above the summary. `force` is set only after the provider refused the request."""
        window = self.cfg.context_window
        target = int(window * self.cfg.compact_at * 0.8)
        budget = summary_budget(window)
        before_est = self.estimate(messages, schemas)
        status = self.verify.status_line()

        def prefix(summary: str, next_step: str = "") -> list[dict[str, Any]]:
            line = f"{status} | next: {next_step}" if next_step else status
            return [messages[0], user_message(f"{line}\n\n{task}\n\n{SUMMARY_MARKER}\n{summary}")]

        newest = estimate_messages(messages[last_turn_start(messages):])
        fixed = estimate_tokens(json.dumps(schemas)) + estimate_messages(prefix(""))
        # The newest turn survives compaction whole and the target is met without it or not
        # at all (the trace says which). Only a provider that has already refused the request
        # may cost that turn, and only when it cannot fit in the window on its own.
        keep_last = not (force and fixed + newest > window)
        if keep_last:
            cut = recent_cut(messages, available=max(target - fixed - budget, newest),
                             preferred=int(window * self.cfg.keep_recent_ratio))
        else:
            cut = len(messages)
        summary = self.summarize(messages[1:cut], budget) if cut > 2 else None
        accepted = bool(summary) and estimate_tokens(summary) <= 2 * budget
        if accepted:
            # The full NEXT line sits in the summary body below; the status line quotes a
            # one-line cut of it.
            history = prefix(summary, truncate_line(next_step_hint(summary), 160)) + messages[cut:]
            elided = 0
        else:
            # Older turns only: the newest turn's results stay readable.
            history = messages
            elided = elide_tool_results(history, 2, cut)
        self.reset_anchor(history, schemas)
        self.report.metrics.compaction_calls += 1
        self.last_compaction_turn = turn
        after_est = self.estimate(history, schemas)
        if accepted:
            reason = ("within_target" if after_est <= target else
                      "fixed_prefix_exceeds_target" if fixed > target else "last_turn_exceeds_target")
        else:
            reason = ("fixed_prefix_exceeds_target" if fixed > target else
                      "no_older_turns" if cut <= 2 else
                      "summary_unavailable" if summary is None else "summary_exceeds_target")
        self.report.compaction({
            "event": "compaction", "turn": turn, "forced": force,
            "strategy": "elide+summary" if accepted else "elide-only", "reason": reason,
            "target_tokens": target, "target_met": after_est <= target, "kept_last_turn": keep_last,
            "summary_budget": budget, "elided_tool_results": elided,
            "messages_before": len(messages), "messages_after": len(history),
            "est_before": before_est, "est_after": after_est,
            "summary_chars": len(summary) if accepted else 0, "summary": summary if accepted else ""})
        return history

    # --- summarising ----------------------------------------------------------

    def summarize(self, prefix: list[dict[str, Any]], max_tokens: int) -> str | None:
        """Ask the model for a handover of `prefix`, or None when no summary can be had.

        `max_tokens` caps the summary's size in the context, not what the call may produce:
        providers bill hidden reasoning as completion tokens, so the call gets ample output
        room and only the visible text is judged. A reply that hit that room is NOT a
        summary — it looks complete but is cut mid-thought — and neither is a tool
        invocation. Either gets one retry with the other prompt, which then goes first from
        now on. Cut again, a second tool invocation or an empty reply: None, and the caller
        falls back to eliding tool results."""
        limit = max(6000, int(self.cfg.context_window * 3))
        text = clip_text(flatten(prefix), limit) or "(nothing to summarize)"
        output_budget = max(3072, 2 * max_tokens)
        order = [self.preferred_prompt] + [index for index in range(len(SUMMARY_PROMPTS))
                                           if index != self.preferred_prompt]
        for attempt, index in enumerate(order, 1):
            prompt = SUMMARY_PROMPTS[index]
            self.report.metrics.summarizer_calls += 1
            try:
                reply = self.llm.complete(
                    [{"role": "system", "content": prompt.text}, {"role": "user", "content": text}],
                    None, output_budget, "compaction")
            except (ContextOverflow, LLMError) as exc:
                self.report.summary_failed(attempt, exc)
                break
            finish = reply.usage.finish_reason
            is_call = bool(reply.tool_calls or finish in ("tool_calls", "function_call")
                           or SUMMARY_CALL_MARKUP.search(reply.content))
            self.report.summary_attempt(self.report.metrics.turns, attempt, prompt.label, finish,
                                        output_budget, reply.content, is_call)
            if is_call:
                self.report.metrics.summary_tool_call_replies += 1
                if attempt == 1:
                    # Without deliberation a model often answers by "doing" the next step.
                    self.report.summary_was_tool_call(attempt, SUMMARY_PROMPTS[order[1]].label)
                    self.preferred_prompt = order[1]
                    continue
                self.report.summary_was_tool_call_again()
                break
            if finish == "length":
                retry = SUMMARY_PROMPTS[order[attempt]] if attempt < len(order) else None
                self.report.summary_cut(attempt, prompt.label, output_budget, retry.label if retry else None)
                # A prompt that did not fit goes second from now on, whatever the retry does.
                self.preferred_prompt = order[1]
                if attempt == 1:
                    self.report.metrics.summary_length_retries += 1
                continue
            if not reply.content:
                self.report.summary_empty(attempt, finish)
                break
            self.preferred_prompt = index
            return reply.content
        self.report.metrics.summary_fallbacks += 1
        return None
