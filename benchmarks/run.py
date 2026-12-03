#!/usr/bin/env python3
"""Run loolaharness benchmarks.

Fixtures (benchmarks/<name>_project) define the task, the grader config and the
modes that make sense for them. Each mode gets a fresh copy of the fixture, runs
the real agent, then benchmarks/grade.py scores the result. Produces:
  benchmarks/runs/<utc>-<pid>/<mode>/{project,traces,console.log,grade.json}
  benchmarks/runs/<utc>-<pid>/results.json

With --repeat N every mode runs N times on fresh copies, in directories `<mode>-<k>`,
and results.json carries a per-mode overview (medians and ranges) next to the runs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
GRADER = ROOT / "benchmarks" / "grade.py"

V2 = ROOT / "agent2.py"
V1 = ROOT / "agent.py"


def _seed(name: str) -> Path:
    return ROOT / "benchmarks" / f"{name}_project"


# Modes are (agent, cli args, env overrides). Env overrides are applied on top of
# the caller's environment so `CONTEXT_WINDOW=... make benchmarks` still works.
MODES = {
    "baseline": {"agent": V1, "args": [], "env": {}},
    "static":   {"agent": V2, "args": ["--tools", "static", "--compaction", "off"], "env": {}},
    "dynamic":  {"agent": V2, "args": ["--tools", "dynamic", "--compaction", "on"], "env": {}},
    # Long-range context test: same agent, compaction forced every few turns.
    "compact":  {"agent": V2, "args": ["--tools", "dynamic", "--compaction", "on"],
                 "env": {"CONTEXT_WINDOW": "6000", "COMPACT_AT": "0.5"}},
    # Oracle: identical agent and tools, but compaction off and a window the whole
    # task fits into — the best the model can do without losing anything.
    "oracle":   {"agent": V2, "args": ["--tools", "dynamic", "--compaction", "off"],
                 "env": {"CONTEXT_WINDOW": "200000"}},
}

FIXTURES = {
    "sample": {
        "task": ("Fix all failing tests in this project. Run the tests to confirm they pass. "
                 "Do not modify anything under tests/."),
        "modes": ["baseline", "static", "dynamic"],
        "max_turns": 60,
    },
    "longrange": {
        "task": ("Implement the inventory package described in SPEC.md so that every test in "
                 "tests/ passes. Read SPEC.md completely before writing code and follow it "
                 "exactly; do not modify SPEC.md, tests/ or skills/. Run the tests to confirm."),
        "modes": ["compact", "oracle"],
        "max_turns": 120,
        "timeout": 1800,
    },
}


def parse_summary(output: str) -> dict | None:
    for line in output.splitlines():
        if line.startswith("RUN_SUMMARY "):
            try:
                return json.loads(line[len("RUN_SUMMARY "):])
            except json.JSONDecodeError:
                return None
    return None


def last_lines(text: str, limit: int = 8) -> str:
    lines = [line.rstrip() for line in text.strip().splitlines() if line.strip()]
    return "\n".join(lines[-limit:])[:1200]


def run_mode(name: str, fixture: dict, fixture_name: str, run_dir: Path,
             task: str, timeout: float, max_turns: int, label: str | None = None) -> dict:
    """One run of a mode on a fresh copy of the fixture. `label` names the directory:
    the mode itself, or `compact-3` for the third repeat."""
    config = MODES[name]
    mode_dir = run_dir / (label or name)
    project = mode_dir / "project"
    mode_dir.mkdir(parents=True)
    shutil.copytree(_seed(fixture_name), project,
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))

    env = os.environ.copy()
    venv_bin = str(ROOT / ".venv" / "bin")
    env["PATH"] = venv_bin + os.pathsep + env.get("PATH", "")
    env["VIRTUAL_ENV"] = str(ROOT / ".venv")
    env["MAX_TURNS"] = str(max_turns)
    env["TRACE_DIR"] = str(mode_dir / "traces")
    env.update(config["env"])
    command = [sys.executable, str(config["agent"]), task]
    if config["agent"] == V2:
        env["TEST_COMMAND"] = f"{shlex.quote(sys.executable)} -m pytest -q"
        command.extend(["--workdir", str(project), *config["args"]])

    started = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(command, cwd=project, env=env, capture_output=True,
                              text=True, timeout=timeout)
        output = proc.stdout + proc.stderr
        exit_code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        output = stdout + stderr
        exit_code = -1
    elapsed = round(time.monotonic() - started, 1)
    (mode_dir / "console.log").write_text(output, encoding="utf-8")

    summary = parse_summary(output)
    if summary:
        status = summary.get("status", "error")
        fields = {k: summary.get(k) for k in (
            "turns", "tool_calls", "prompt_tokens", "completion_tokens", "total_tokens",
            "compaction_calls", "compaction_prompt_tokens", "compaction_completion_tokens",
            "reasoning_tokens", "compaction_reasoning_tokens",
            "unloaded_tool_calls", "estimated_context_max", "trace_file")}
    else:
        fields = {k: None for k in (
            "turns", "tool_calls", "prompt_tokens", "completion_tokens", "total_tokens",
            "compaction_calls", "compaction_prompt_tokens", "compaction_completion_tokens",
            "reasoning_tokens", "compaction_reasoning_tokens",
            "unloaded_tool_calls", "estimated_context_max", "trace_file")}
        if name == "baseline":
            fields["turns"] = len(re.findall(r"🔄 Turn \d+", output))
            fields["tool_calls"] = len(re.findall(r"🔧 Tool:", output))
            if "✅ Agent finished" in output:
                status = "finished"
            elif "Max turns" in output:
                status = "max_turns"
            else:
                status = "error"
        else:
            status = "timeout" if timed_out else "error"
    if timed_out:
        status = "timeout"

    grade: dict = {}
    if project.is_dir():
        graded = subprocess.run(
            [sys.executable, str(GRADER), "--project", str(project),
             "--fixture", fixture_name, "--json"],
            capture_output=True, text=True, timeout=600,
        )
        (mode_dir / "grade.json").write_text(graded.stdout, encoding="utf-8")
        try:
            grade = json.loads(graded.stdout)
        except json.JSONDecodeError:
            pass

    result = {
        "mode": name,
        "label": label or name,
        "fixture": fixture_name,
        "status": status,
        **fields,
        "elapsed_s": elapsed,
        "score": grade.get("score", "n/a"),
        "score_value": grade.get("score_value", 0.0),
        "passed": grade.get("passed", 0),
        "tests_total": grade.get("tests_total", 0),
        "protected_intact": grade.get("protected_intact", False),
        "imports_ok": grade.get("imports_ok", False),
        "failed_by_file": grade.get("failed_by_file", {}),
        "lost_spec_hints": grade.get("lost_spec_hints", []),
        "exit_code": exit_code,
        "console_log": str(mode_dir / "console.log"),
        "error": None if status == "finished" else last_lines(output),
    }
    print(f"  {label or name}: {status}, score {result['score']}, "
          f"compactions {fields['compaction_calls']}, {elapsed}s")
    for hint in result["lost_spec_hints"]:
        print(f"      LOST: {hint}")
    return result


def format_table(results: list[dict]) -> str:
    rows = ["| run | status | turns | tool calls | tokens in/out | compactions | score | time |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for item in results:
        tokens = "—"
        if item.get("prompt_tokens") is not None:
            tokens = f"{item['prompt_tokens']}/{item['completion_tokens']}"
        compactions = "—" if item.get("compaction_calls") is None else item["compaction_calls"]
        turns = "—" if item.get("turns") is None else item["turns"]
        calls = "—" if item.get("tool_calls") is None else item["tool_calls"]
        rows.append(f"| {item['label']} | {item['status']} | {turns} | {calls} | {tokens} | "
                    f"{compactions} | {item['score']} | {item['elapsed_s']}s |")
    return "\n".join(rows)


def median(values: list) -> float | int | None:
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def overview(items: list[dict]) -> dict:
    """Median and range of a mode's runs. Single runs vary far more than the modes do,
    so a comparison of one run against one run says more about the model's mood."""
    def med(key: str):
        return median([item[key] for item in items if item.get(key) is not None])
    tokens = [item["total_tokens"] for item in items if item.get("total_tokens") is not None]
    return {
        "runs": len(items),
        "finished": sum(1 for item in items if item["status"] == "finished"),
        "scores": [str(item["score"]) for item in items],
        "turns_median": med("turns"),
        "compactions_median": med("compaction_calls"),
        "prompt_tokens_median": med("prompt_tokens"),
        "completion_tokens_median": med("completion_tokens"),
        "total_tokens_median": med("total_tokens"),
        "total_tokens_min": min(tokens) if tokens else None,
        "total_tokens_max": max(tokens) if tokens else None,
    }


def format_overview(results: list[dict], modes: list[str]) -> str:
    lines = []
    for name in modes:
        stats = overview([item for item in results if item["mode"] == name])
        if stats["total_tokens_median"] is None:
            continue
        scores = ", ".join(stats["scores"])
        lines.append(f"  {name}: {stats['finished']}/{stats['runs']} finished ({scores}) | "
                     f"turns {stats['turns_median']:g} | compactions {stats['compactions_median']:g} | "
                     f"tokens {stats['total_tokens_median']:g} "
                     f"(min {stats['total_tokens_min']}, max {stats['total_tokens_max']})")
    return "Median per mode:\n" + "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run loolaharness benchmarks.")
    parser.add_argument("--fixture", choices=sorted(FIXTURES), default="sample")
    parser.add_argument("--task", help="override the fixture's task")
    parser.add_argument("--modes", help="comma-separated subset of the fixture's modes")
    parser.add_argument("--timeout", type=float, help="seconds per mode (fixture default)")
    parser.add_argument("--max-turns", type=int, help="shared turn cap (fixture default)")
    parser.add_argument("--repeat", type=int, default=1,
                        help="run every mode N times on fresh copies and report medians (default 1)")
    args = parser.parse_args()

    fixture_name = args.fixture
    fixture = FIXTURES[fixture_name]
    seed = _seed(fixture_name)
    if not seed.is_dir():
        print(f"Missing fixture: {seed}")
        return 2
    task = args.task or fixture["task"]
    modes = [m.strip() for m in (args.modes or ",".join(fixture["modes"])).split(",") if m.strip()]
    unknown = [m for m in modes if m not in MODES]
    if unknown:
        print(f"Unknown modes: {', '.join(unknown)}; known: {', '.join(MODES)}")
        return 2
    timeout = args.timeout or fixture.get("timeout", 1800)
    max_turns = args.max_turns or fixture["max_turns"]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = ROOT / "benchmarks" / "runs" / f"{stamp}-{os.getpid()}"
    run_dir.mkdir(parents=True)

    model = os.getenv("LLM_MODEL", "").strip() or "<unset>"
    print(f"Benchmark run: {run_dir}")
    print(f"Fixture: {fixture_name} | model: {model} | max turns: {max_turns}")
    print(f"Task: {task}")
    results = []
    repeat = max(1, args.repeat)
    for name in modes:
        for index in range(1, repeat + 1):
            label = name if repeat == 1 else f"{name}-{index}"
            print(f"\n== {label} ==")
            results.append(run_mode(name, MODES[name], fixture_name, run_dir, task, timeout,
                                    max_turns, label))

    payload = {"fixture": fixture_name, "task": task, "model": model, "started": stamp,
               "max_turns": max_turns, "repeat": repeat, "modes": results,
               "overview": {name: overview([item for item in results if item["mode"] == name])
                            for name in modes}}
    (run_dir / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("\n" + format_table(results))
    if repeat > 1:
        print("\n" + format_overview(results, modes))
    print(f"\nresults: {run_dir / 'results.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
