"""Run configuration: what the agent may do and where it talks to.

A `Config` is filled from the environment (`.env` first, see `cli.main`) and from the
command line; the flags win over the variables. `validate` turns a configuration that
cannot run into one readable message instead of a stack trace halfway through a run.
"""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent      # the repository, where `.env` lives
ENV_FILE = ROOT / ".env"

ToolsMode = Literal["static", "dynamic"]
Switch = Literal["on", "off"]


class ConfigError(ValueError):
    """A configuration that cannot run; the message is the whole complaint."""


@dataclass
class Config:
    # Connection.
    base_url: str                     # an OpenAI-compatible endpoint, without a trailing slash
    api_key: str
    model: str

    # Where the agent works and what it may spend.
    workdir: Path
    trace_dir: Path
    timeout: float = 120.0            # seconds per LLM request
    bash_timeout: int = 120           # seconds per shell command
    max_turns: int = 200
    max_output_tokens: int = 8192
    max_tool_output: int = 20000      # characters of one tool result the model gets to see

    # Switches.
    tools: ToolsMode = "dynamic"
    compaction: Switch = "on"
    summary_thinking: Switch = "on"   # `off` asks the provider to skip hidden reasoning on summaries

    # Compaction, in tokens of the window unless stated otherwise.
    context_window: int = 128000
    compact_at: float = 0.8           # compact once the estimate reaches this share of the window
    keep_recent_ratio: float = 0.25   # share of the window kept verbatim when compacting
    compact_min_turns: int = 3        # turns to wait between two compactions

    # Verification.
    max_truncation_prompts: int = 3   # nudges to continue after a reply cut off at max_tokens
    max_final_test_runs: int = 3      # times the harness may re-run the tests before giving up

    @classmethod
    def from_args(cls, args: argparse.Namespace) -> Config:
        """Environment first; the command line wins where it says something."""
        workdir = Path(args.workdir or os.getcwd()).expanduser().resolve()
        trace_dir = Path(os.getenv("TRACE_DIR", str(ROOT / "traces"))).expanduser().resolve()
        return cls(
            base_url=os.getenv("LLM_BASE_URL", "").strip().rstrip("/"),
            api_key=os.getenv("LLM_API_KEY", "").strip(),
            model=os.getenv("LLM_MODEL", "").strip(),
            timeout=_env_float("LLM_TIMEOUT", 120.0),
            workdir=workdir,
            trace_dir=trace_dir,
            bash_timeout=_env_int("BASH_TIMEOUT", 120),
            max_turns=args.max_turns or _env_int("MAX_TURNS", 200),
            max_output_tokens=_env_int("MAX_OUTPUT_TOKENS", 8192),
            max_tool_output=_env_int("MAX_TOOL_OUTPUT", 20000),
            tools=(args.tools or os.getenv("AGENT_TOOLS", "dynamic")).lower(),
            compaction=(args.compaction or os.getenv("AGENT_COMPACTION", "on")).lower(),
            summary_thinking=os.getenv("SUMMARY_THINKING", "on").lower(),
            context_window=args.context_window or _env_int("CONTEXT_WINDOW", 128000),
            compact_at=_env_float("COMPACT_AT", 0.8),
            keep_recent_ratio=_env_float("KEEP_RECENT_RATIO", 0.25),
            compact_min_turns=_env_int("COMPACT_MIN_TURNS", 3),
            max_truncation_prompts=_env_int("MAX_TRUNCATION_PROMPTS", 3),
            max_final_test_runs=_env_int("MAX_FINAL_TEST_RUNS", 3),
        )

    def validate(self) -> None:
        """Raise ConfigError naming the first thing that cannot run."""
        missing = [name for name, value in (("LLM_BASE_URL", self.base_url), ("LLM_API_KEY", self.api_key),
                                            ("LLM_MODEL", self.model)) if not value]
        if missing:
            raise ConfigError(f"Missing required config: {', '.join(missing)}\nFill them in: {ENV_FILE}")
        for label, value, allowed in (("tools mode", self.tools, ("static", "dynamic")),
                                      ("compaction mode", self.compaction, ("on", "off")),
                                      ("SUMMARY_THINKING", self.summary_thinking, ("on", "off"))):
            if value not in allowed:
                raise ConfigError(f"Invalid {label}: {value!r} (expected {'|'.join(allowed)})")
        if not self.workdir.is_dir():
            raise ConfigError(f"Workdir does not exist: {self.workdir}")


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _env_float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))
