#!/usr/bin/env python3
"""Prompt-cache hit share of benchmark runs.

The provider reports how many prompt tokens were served from its prefix cache; the
harness sums them into `cached_tokens` of the run summary. This script prints the hit
share of every run, the median per mode and — for the modes that compact — the share by
the number of compactions in the run. A compaction rewrites the start of the history, so
everything after it has to be cached again: that is where the cache pays for a summary.

Usage: analyze_cache.py benchmarks/runs/<run> [benchmarks/runs/<run> ...] [--json]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path


def hit_share(cached: int, prompt: int) -> float | None:
    """Percent of the prompt tokens that came from the cache."""
    return round(100 * cached / prompt, 1) if prompt else None


def run_summary(mode_dir: Path) -> dict | None:
    """The run_summary record of the mode's trace; None when the run never got there."""
    traces = sorted((mode_dir / "traces").glob("*.jsonl"))
    if not traces:
        return None
    records = [json.loads(line) for line in traces[0].read_text(encoding="utf-8").splitlines()]
    return next((r for r in reversed(records) if r.get("event") == "run_summary"), None)


def rows_of(run_dir: Path) -> list[dict]:
    """One row per mode directory of the run."""
    results = json.loads((run_dir / "results.json").read_text(encoding="utf-8"))
    rows = []
    for item in results["modes"]:
        summary = run_summary(run_dir / item["label"])
        if summary is None:
            continue
        rows.append({"run": run_dir.name, "label": item["label"], "mode": item["mode"],
                     "compactions": summary["compaction_calls"], "turns": summary["turns"],
                     "prompt_tokens": summary["prompt_tokens"], "cached_tokens": summary["cached_tokens"],
                     "hit_share": hit_share(summary["cached_tokens"], summary["prompt_tokens"])})
    return rows


def analyze(rows: list[dict]) -> dict:
    """Medians per mode and, for the modes that compact, the shares by compaction count."""
    by_mode: dict[str, list[dict]] = {}
    for row in rows:
        by_mode.setdefault(row["mode"], []).append(row)
    modes = {}
    for mode, mode_rows in sorted(by_mode.items()):
        shares = [row["hit_share"] for row in mode_rows if row["hit_share"] is not None]
        modes[mode] = {"runs": len(mode_rows), "compacting": any(row["compactions"] for row in mode_rows),
                       "min": min(shares), "median": statistics.median(shares), "max": max(shares)} if shares else {}
    by_count: dict[int, list[float]] = {}
    for mode, info in modes.items():
        if info.get("compacting"):
            for row in by_mode[mode]:
                if row["hit_share"] is not None:
                    by_count.setdefault(row["compactions"], []).append(row["hit_share"])
    counts = {n: {"runs": len(shares), "min": min(shares), "median": statistics.median(shares), "max": max(shares)}
              for n, shares in sorted(by_count.items())}
    return {"modes": modes, "by_compactions": counts}


def main() -> int:
    parser = argparse.ArgumentParser(description="Prompt-cache hit share of benchmark runs.")
    parser.add_argument("run_dirs", type=Path, nargs="+", help="benchmarks/runs/<run>")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    rows = [row for run_dir in args.run_dirs for row in rows_of(run_dir)]
    if not rows:
        print("No run summary in the traces of " + ", ".join(str(d) for d in args.run_dirs))
        return 2
    analysis = analyze(rows)
    if args.json:
        print(json.dumps({"runs": rows, **analysis}, indent=2))
        return 0

    columns = f"  {'run':<10} {'mode':<8} {'compactions':>11} {'turns':>5} {'prompt':>9} {'cached':>9} {'hit share':>9}"
    for run_dir in args.run_dirs:
        run_rows = [row for row in rows if row["run"] == run_dir.name]
        print(f"run {run_dir.name}")
        print(columns)
        for row in run_rows:
            share = f"{row['hit_share']:.1f}%" if row["hit_share"] is not None else "—"
            print(f"  {row['label']:<10} {row['mode']:<8} {row['compactions']:>11} {row['turns']:>5} "
                  f"{row['prompt_tokens']:>9,} {row['cached_tokens']:>9,} {share:>9}")
    print("median hit share per mode (min … max)")
    for mode, info in analysis["modes"].items():
        print(f"  {mode:<8} {info['median']:>5.1f}%  ({info['min']:.1f} … {info['max']:.1f}), {info['runs']} runs")
    if analysis["by_compactions"]:
        print("hit share by compactions per run, in the modes that compact")
        print(f"  {'compactions':>11} {'runs':>4} {'min':>6} {'median':>7} {'max':>6}")
        for count, info in analysis["by_compactions"].items():
            print(f"  {count:>11} {info['runs']:>4} {info['min']:>5.1f}% {info['median']:>6.1f}% {info['max']:>5.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
