"""loolaharness — a coding agent built to spend fewer tokens on a long task.

On top of the usual bash-and-files loop it has two mechanisms:

* dynamic tool loading — the system prompt carries a short catalog only, and a tool's full
  schema is exposed after the model asks for it with `load_tools`;
* context compaction — old tool results are elided for free, and when the request is still
  too big, the model itself summarises the older turns. The newest turn is never touched.

Both are switchable for A/B runs (`--tools static|dynamic`, `--compaction on|off`). Token
usage is read from the API `usage` field, and every run writes a JSONL trace.

The package, in the order a request flows through it:

    cli.py           the flags, the `.env` file, the exit codes
    config.py        Config: environment, flags, validation
    loop.py          Agent: the turn loop, truncation recovery, the final verification
    prompts.py       every text the harness composes for the model
    tools.py         the tool registry, the tools, skills, the workspace sandbox
    llm.py           the OpenAI-compatible client: messages, retries, usage, errors
    compaction.py    context estimate, cut, elide, summarise
    verification.py  is the test suite green on exactly this tree?
    reporting.py     console, JSONL trace and counters: one method per happening
    text.py          clipping and token estimates

`agent2.py` at the repository root is the command-line entry point.
"""
from __future__ import annotations

from loolaharness.cli import main
from loolaharness.compaction import Compactor
from loolaharness.config import Config, ConfigError
from loolaharness.llm import ContextOverflow, LLMClient, LLMError
from loolaharness.loop import Agent
from loolaharness.prompts import (
    COMPACT_RETRY_SYSTEM_PROMPT,
    COMPACT_SYSTEM_PROMPT,
    STATUS_MARKER,
    SUMMARY_MARKER,
)
from loolaharness.tools import Toolbox
from loolaharness.verification import VerificationTracker, parse_pytest_summary

__all__ = [
    "Agent",
    "COMPACT_RETRY_SYSTEM_PROMPT",
    "COMPACT_SYSTEM_PROMPT",
    "STATUS_MARKER",
    "SUMMARY_MARKER",
    "Compactor",
    "Config",
    "ConfigError",
    "ContextOverflow",
    "LLMClient",
    "LLMError",
    "Toolbox",
    "VerificationTracker",
    "main",
    "parse_pytest_summary",
]
