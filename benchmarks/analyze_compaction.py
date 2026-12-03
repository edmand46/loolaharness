#!/usr/bin/env python3
"""Analyze compaction quality in a benchmark run.

For every summary written during a run, check which SPEC facts survived. A fact is
a (label, regex) pair matched case-insensitively against the summary text. Reports
per-summary recall and the facts that were dropped, and how often the agent
re-read the sources (SPEC, tests) after a compaction — the behavioural signal that
it did not trust the summary.

Usage: analyze_compaction.py benchmarks/runs/<run>/<mode> [--fixture longrange]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Facts that exist only in SPEC.md and are required by tests later in the task.
FACTS = {
    "longrange": [
        ("units.one_space",        r"one space|exactly one space"),
        ("units.kg_to_g",          r"kg.*g|g.*base|1000"),
        ("units.l_to_ml",          r"\bml\b|litre|liter"),
        ("units.piece_own_base",   r"piece"),
        ("units.one_decimal",      r"decimal|\.1f|one decimal"),
        ("money.integer_cents",    r"cents"),
        ("money.dollar_required",  r"\$|dollar"),
        ("money.half_up",          r"half.?up|round"),
        ("money.neg_sign_after",   r"\$-|negative|sign"),
        ("validation.sku_pattern", r"SKU|sku|\[A-Z\]\{3\}"),
        ("validation.uppercase",   r"upper|case"),
        ("validation.name_3_40",   r"3|40|length|char"),
        ("validation.forbidden",   r"<|>|&|forbid"),
        ("sorting.order",          r"category|sort|qty|desc"),
        ("errors.inventory_error", r"InventoryError|code"),
        ("errors.unknown",         r"UNKNOWN"),
        ("store.base_unit",        r"base unit"),
        ("store.dup_nf",           r"DUP|NF"),
        ("store.category_first_letter", r"first letter"),
        ("store.valueerror_passthrough", r"ValueError"),
        ("report.two_spaces",      r"two spaces|2 spaces|double space"),
        ("report.header",          r"Inventory report|report"),
        ("report.total_line",      r"Total"),
    ],
}

REREAD_PATTERNS = {
    "SPEC": re.compile(r"SPEC\.md"),
    "tests": re.compile(r"tests/"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode_dir", type=Path, help="benchmarks/runs/<run>/<mode>")
    parser.add_argument("--fixture", choices=sorted(FACTS), default="longrange")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    traces = list((args.mode_dir / "traces").glob("*.jsonl"))
    if not traces:
        print(f"No trace in {args.mode_dir / 'traces'}")
        return 2
    rows = [json.loads(line) for line in traces[0].read_text().splitlines()]
    facts = FACTS[args.fixture]

    compactions = [r for r in rows if r["event"] == "compaction"]
    tools = [r for r in rows if r["event"] == "tool"]
    turns = max((r["turn"] for r in rows if r["event"] == "llm"), default=0)
    # Older traces have no turn on compaction events; infer it from the next llm record.
    for idx, r in enumerate(rows):
        if r["event"] == "compaction" and "turn" not in r:
            r["turn"] = next((x["turn"] for x in rows[idx:] if x["event"] == "llm"), 0)

    per_summary = []
    for index, c in enumerate(compactions, 1):
        if c["strategy"] != "elide+summary":
            per_summary.append({"n": index, "turn": c.get("turn"), "strategy": c["strategy"],
                                "recall": None, "dropped": [f[0] for f in facts]})
            continue
        text = c.get("summary", "")
        kept = [label for label, rx in facts if re.search(rx, text, re.I)]
        dropped = [label for label, _ in facts if label not in kept]
        per_summary.append({
            "n": index, "turn": c.get("turn"), "strategy": c["strategy"],
            "recall": round(len(kept) / len(facts), 3),
            "kept": kept, "dropped": dropped,
            "summary_chars": c["summary_chars"],
        })

    # Re-reads: tool calls after the first compaction that touch SPEC.md or tests/.
    first_compact_turn = compactions[0]["turn"] if compactions else None
    rereads = {"SPEC": 0, "tests": 0}
    if first_compact_turn is not None:
        for t in tools:
            if t["turn"] > first_compact_turn and t["name"] in ("bash", "read_file"):
                for label, rx in REREAD_PATTERNS.items():
                    if rx.search(t["arguments"]):
                        rereads[label] += 1

    summaries_with_text = [s for s in per_summary if s["recall"] is not None]
    result = {
        "mode_dir": str(args.mode_dir),
        "turns": turns,
        "compactions": len(compactions),
        "elide_only": sum(1 for s in per_summary if s["strategy"] == "elide-only"),
        "summaries": per_summary,
        "mean_recall": (round(sum(s["recall"] for s in summaries_with_text) / len(summaries_with_text), 3)
                        if summaries_with_text else None),
        "rereads_after_compaction": rereads,
    }

    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"turns {turns} | compactions {len(compactions)} "
          f"(elide-only {result['elide_only']}) | mean summary recall {result['mean_recall']}")
    for s in per_summary:
        if s["recall"] is None:
            print(f"  #{s['n']} turn {s['turn']}: {s['strategy']} (no summary written)")
            continue
        print(f"  #{s['n']} turn {s['turn']}: recall {s['recall']:.2f} "
              f"({len(s['kept'])}/{len(facts)}), {s['summary_chars']} chars")
        if s["dropped"]:
            print(f"       dropped: {', '.join(s['dropped'])}")
    print(f"re-reads after first compaction: SPEC x{rereads['SPEC']}, tests x{rereads['tests']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
