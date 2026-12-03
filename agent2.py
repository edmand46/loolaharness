"""loolaharness v2 — command-line entry point.

The implementation is the `loolaharness` package next to this file; its `__init__` has the
map. This file is what `benchmarks/run.py`, the offline tests and the README execute, and it
keeps exporting the names the tests import from `agent2`.
"""
import sys

from loolaharness import (
    COMPACT_RETRY_SYSTEM_PROMPT,
    COMPACT_SYSTEM_PROMPT,
    STATUS_MARKER,
    SUMMARY_MARKER,
    Agent,
    Config,
    VerificationTracker,
)
from loolaharness.cli import main

__all__ = [
    "COMPACT_RETRY_SYSTEM_PROMPT",
    "COMPACT_SYSTEM_PROMPT",
    "STATUS_MARKER",
    "SUMMARY_MARKER",
    "Agent",
    "Config",
    "VerificationTracker",
    "main",
]

if __name__ == "__main__":
    sys.exit(main())
