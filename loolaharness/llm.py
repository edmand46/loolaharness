"""The OpenAI-compatible chat client: retries, usage accounting, the shapes of the
messages it exchanges, and the two errors the rest of the harness tells apart — a request
that does not fit the window (`ContextOverflow`) and everything else (`LLMError`).
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any

import requests

from loolaharness.config import Config
from loolaharness.reporting import Reporter

# How OpenAI-compatible servers say "I do not know this request argument".
UNKNOWN_ARGUMENT = re.compile(
    r"thinking|unrecogni[sz]ed|unknown|unexpected|not supported|unsupported|extra|additional properties",
    re.IGNORECASE,
)
# ...and how they say the request did not fit (never mistaken for the former).
OVERFLOW_MESSAGE = re.compile(r"context|too long|maximum tokens", re.IGNORECASE)


class LLMError(RuntimeError):
    pass


class ContextOverflow(LLMError):
    pass


# --- messages ----------------------------------------------------------------------

def user_message(content: str) -> dict[str, Any]:
    return {"role": "user", "content": content}


def assistant_message(content: str | None, tool_calls: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """An assistant turn: text, tool calls, or both. `content` is None when the turn
    consists of tool calls only."""
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return message


def tool_message(tool_call_id: str, content: str) -> dict[str, Any]:
    """The result of one tool call; it must follow the assistant turn that made the call."""
    return {"role": "tool", "tool_call_id": tool_call_id, "content": content}


# --- what one request costs --------------------------------------------------------

@dataclass(frozen=True)
class Usage:
    """What the provider charged for one request. `reasoning_tokens` is output it bills
    but never returns as content (DeepSeek's `reasoning_content`)."""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    finish_reason: str | None = None

    @classmethod
    def from_response(cls, usage: dict[str, Any] | None, finish_reason: str | None) -> Usage:
        usage = usage if isinstance(usage, dict) else {}
        completion_details = usage.get("completion_tokens_details") or {}
        prompt_details = usage.get("prompt_tokens_details") or {}
        return cls(
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            cached_tokens=int(prompt_details.get("cached_tokens") or 0),
            reasoning_tokens=int(completion_details.get("reasoning_tokens") or 0),
            finish_reason=finish_reason,
        )


@dataclass(frozen=True)
class Reply:
    content: str
    tool_calls: list[dict[str, Any]]
    usage: Usage


# --- the client ----------------------------------------------------------------------

class LLMClient:
    """One `complete()` is one logical request: up to three attempts with backoff on
    connection errors, 429 and 5xx; the trace records only the outcome."""

    def __init__(self, cfg: Config, report: Reporter):
        self.cfg = cfg
        self.report = report
        self._summary_thinking_off = cfg.summary_thinking == "off"

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None,
                 max_tokens: int, purpose: str) -> Reply:
        """Ask the model. `purpose` is "main" or "compaction"; the latter is what lets
        SUMMARY_THINKING=off apply."""
        payload: dict[str, Any] = {"model": self.cfg.model, "messages": messages,
                                   "temperature": 0.1, "max_tokens": max_tokens}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        # SUMMARY_THINKING=off asks the provider to skip the model's hidden reasoning for
        # summaries (DeepSeek bills it as output: ~600 of ~1000 completion tokens per call).
        # It is opt-in: on deepseek-flash the A/B favoured the default — without
        # deliberation the model answered with tool invocations or ran away copying the spec.
        # A provider that does not know the argument rejects it once and is not asked again.
        probing_thinking = purpose == "compaction" and self._summary_thinking_off
        if probing_thinking:
            payload["thinking"] = {"type": "disabled"}
        response, latency_ms = self._send(payload, probing_thinking)
        if response.status_code == 400 and OVERFLOW_MESSAGE.search(response.text):
            raise ContextOverflow(response.text[:1000])
        if response.status_code >= 400:
            raise LLMError(f"LLM HTTP {response.status_code}: {response.text[:2000]}")
        data = response.json()
        choice = data["choices"][0]
        message = choice["message"]
        usage = Usage.from_response(data.get("usage"), choice.get("finish_reason"))
        content = (message.get("content") or "").strip()
        tool_calls = message.get("tool_calls") or []
        self.report.llm_call(
            purpose=purpose, turn=self.report.metrics.turns, usage=usage,
            thinking="disabled" if "thinking" in payload else "default",
            tools_exposed=[tool["function"]["name"] for tool in tools or []], latency_ms=latency_ms)
        return Reply(content, tool_calls, usage)

    def _send(self, payload: dict[str, Any], probing_thinking: bool) -> tuple[requests.Response, int]:
        """POST the payload, retrying what is worth retrying, and return the response with
        the milliseconds the whole exchange took. A provider that rejects the `thinking`
        argument gets the same request once more without it."""
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.cfg.api_key}"}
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
            if (probing_thinking and response.status_code == 400 and UNKNOWN_ARGUMENT.search(response.text)
                    and not OVERFLOW_MESSAGE.search(response.text)):
                self._summary_thinking_off = False
                payload.pop("thinking", None)
                probing_thinking = False
                self.report.thinking_rejected()
                continue
            if response.status_code == 429 or 500 <= response.status_code < 600:
                if attempt == 3:
                    break
                time.sleep(2 ** (attempt - 1))
                continue
            break
        if response is None:
            raise LLMError("LLM request failed: no response")
        return response, int((time.monotonic() - started) * 1000)
