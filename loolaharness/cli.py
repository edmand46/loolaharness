"""Command line: the flags, the `.env` file and the exit codes."""
from __future__ import annotations

import argparse
import sys

from dotenv import load_dotenv

from loolaharness.config import ENV_FILE, Config, ConfigError
from loolaharness.loop import Agent


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="loolaharness v2 — agent baseline with dynamic tools and context compaction.",
        epilog="Example: .venv/bin/python agent2.py 'fix the failing test' --tools static --compaction off",
    )
    parser.add_argument("prompt", nargs="*", help="task for the agent")
    parser.add_argument("--workdir", help="workspace root (default: current directory)")
    parser.add_argument("--tools", choices=["static", "dynamic"],
                        help="static exposes every schema on every request; dynamic loads on demand")
    parser.add_argument("--compaction", choices=["on", "off"], help="context compaction")
    parser.add_argument("--max-turns", type=int, help="safety cap on turns")
    parser.add_argument("--context-window", type=int, help="context window in tokens")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    task = " ".join(args.prompt).strip()
    if not task:
        print("No task provided. Exiting.")
        return 1
    load_dotenv(ENV_FILE)
    cfg = Config.from_args(args)
    try:
        cfg.validate()
    except ConfigError as exc:
        sys.exit(str(exc))
    return 0 if Agent(cfg).run(task) == "finished" else 1
