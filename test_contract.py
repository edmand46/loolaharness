"""Contract lock for the agent: what the harness writes must not change with its layout.

`test_smoke2.py` proves the agent behaves; this file proves a refactor kept that behaviour
byte for byte. Both tests share one run of every smoke scenario.

* test_trace_schema — each event carries exactly the keys in EVENT_KEYS, the final
  run_summary exactly RUN_SUMMARY_KEYS. `benchmarks/run.py` reads the summary line with
  `.get()`, so a renamed key would otherwise turn into a silent `None`.
* test_golden_run — the masked traces and console output of every scenario equal
  test_contract_golden.json.

The scenarios' own checks run as well, so a broken scenario cannot pass as "unchanged".
After a deliberate change of behaviour, re-record the golden file with

    UPDATE_GOLDEN=1 .venv/bin/python -m pytest test_contract.py

and read the diff before committing it.
"""
from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import test_smoke2

ROOT = Path(__file__).resolve().parent
GOLDEN = ROOT / "test_contract_golden.json"
ACTUAL = ROOT / "test_contract_actual.json"
SCRATCH = ROOT / ".smoke2"                       # test_smoke2.BASE

ABOUT = ("Masked traces and console output of every test_smoke2.py scenario. Recorded from the "
         "revision named in _recorded_from; regenerate with UPDATE_GOLDEN=1 and read the diff "
         "before committing.")

# Volatile by nature: wall-clock, durations and the per-run trace file name.
MASKED_FIELDS = frozenset({"ts", "latency_ms", "elapsed_s"})
TRACE_NAME = re.compile(r"\d{8}T\d{6}Z-(?:static|dynamic)-(?:on|off)-\d+\.jsonl")
DURATION = re.compile(r"\b\d+\.\d+s\b")

EVENT_KEYS = {
    "run_start": {"event", "task", "model", "tools_mode", "compaction_mode", "workdir",
                  "context_window", "compact_at", "max_turns", "skills"},
    "llm": {"event", "purpose", "turn", "prompt_tokens", "completion_tokens", "reasoning_tokens",
            "thinking", "tools_exposed", "finish_reason", "latency_ms"},
    "tool": {"event", "turn", "name", "arguments", "result_chars"},
    "compaction": {"event", "turn", "forced", "strategy", "reason", "target_tokens", "target_met",
                   "kept_last_turn", "summary_budget", "elided_tool_results", "messages_before",
                   "messages_after", "est_before", "est_after", "summary_chars", "summary"},
    "summary_attempt": {"event", "turn", "attempt", "prompt", "finish_reason", "max_tokens",
                        "content_chars", "head"},
    "truncation": {"event", "turn", "nudge", "content_chars"},
    "test_run": {"event", "passed", "failed", "errors", "green", "turn", "exit_code"},
    "final_test_run": {"event", "turn", "attempt", "passed", "failed", "errors", "green", "exit_code"},
}
RUN_SUMMARY_KEYS = {
    "event", "status", "model", "tools_mode", "compaction_mode", "turns", "llm_calls", "tool_calls",
    "prompt_tokens", "completion_tokens", "cached_tokens", "reasoning_tokens", "total_tokens",
    "compaction_calls", "compaction_prompt_tokens", "compaction_completion_tokens",
    "compaction_reasoning_tokens", "summarizer_calls", "summary_length_retries", "summary_fallbacks",
    "summary_tool_call_replies", "test_runs", "final_test_reruns", "stale_finishes_avoided",
    "verified_at_finish", "unloaded_tool_calls", "truncated_replies", "estimated_context_max",
    "elapsed_s", "trace_file",
}
OPTIONAL_KEYS = {"summary_attempt": {"rejection"}}     # only on a reply that was a tool call


@pytest.fixture(scope="module")
def recorded(tmp_path_factory):
    """One run of every smoke scenario, with everything the agent wrote collected."""
    kept = tmp_path_factory.mktemp("kept")
    counter = itertools.count()
    real_rmtree, real_run = shutil.rmtree, subprocess.run

    def keep(path, *args, **kwargs):
        """Stand-in for shutil.rmtree: the scenarios delete their scratch directories when they
        are done, and the traces go with them. Move the directory aside instead."""
        path = Path(path)
        if path.exists():
            target = kept / f"{next(counter):03d}_{path.name}"
            try:
                os.rename(path, target)
            except OSError:                           # scratch and tmp on different volumes
                shutil.copytree(path, target)
                real_rmtree(path)
        return None

    subprocess_console = []

    def recording_run(command, *args, **kwargs):
        proc = real_run(command, *args, **kwargs)
        if isinstance(command, list) and len(command) > 1 and command[1] == str(test_smoke2.AGENT):
            workdir = Path(command[command.index("--workdir") + 1])
            label = "(repository root)" if workdir == ROOT else workdir.name
            subprocess_console.append([label, proc.stdout + proc.stderr])
        return proc

    real_rmtree(SCRATCH, ignore_errors=True)       # a stale scratch dir must not leak into the recording
    console = io.StringIO()
    with pytest.MonkeyPatch.context() as patched, contextlib.redirect_stdout(console):
        patched.setattr(shutil, "rmtree", keep)
        patched.setattr(subprocess, "run", recording_run)
        try:
            test_smoke2.main()
        except SystemExit as exc:
            tail = console.getvalue().strip().splitlines()[-20:]
            pytest.fail(f"a test_smoke2 scenario failed (exit {exc.code}); last output:\n"
                        + "\n".join(tail), pytrace=False)
    return {"traces": collect(kept), "console": {"in_process": console.getvalue(),
                                                  "subprocess": subprocess_console}}


def collect(root: Path) -> dict[str, list[list[dict]]]:
    """Every trace file, grouped by the scenario that wrote it."""
    groups: dict[str, list[list[dict]]] = {}
    for path in sorted(root.rglob("*.jsonl")):
        folder = path.parent.parent if path.parent.name == "traces" else path.parent
        label = re.sub(r"^\d+_", "", folder.name)
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        groups.setdefault(label, []).append(records)
    # Two agents in one scenario write two files whose names carry a timestamp: order by content.
    for runs in groups.values():
        runs.sort(key=lambda records: json.dumps(records, sort_keys=True))
    return dict(sorted(groups.items()))


def mask(value):
    """Drop what differs between two runs of the same code; keep everything else."""
    if isinstance(value, dict):
        return {key: "<masked>" if key in MASKED_FIELDS else mask(item) for key, item in value.items()}
    if isinstance(value, list):
        return [mask(item) for item in value]
    if isinstance(value, str):
        text = value.replace(str(SCRATCH), "<ROOT>/.smoke2").replace(str(ROOT), "<ROOT>")
        text = TRACE_NAME.sub("<trace>", text)
        text = re.sub(r'"elapsed_s": [0-9.]+', '"elapsed_s": <masked>', text)
        return DURATION.sub("<duration>", text)
    return value


def revision() -> str:
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                          cwd=ROOT).stdout.strip() or "unknown"
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout
    return f"{head} (with uncommitted changes)" if dirty.strip() else head


def test_trace_schema(recorded):
    seen = set()
    for label, runs in recorded["traces"].items():
        for records in runs:
            for record in records:
                event = record["event"]
                keys = set(record) - {"ts"}
                required = RUN_SUMMARY_KEYS if event == "run_summary" else EVENT_KEYS[event]
                allowed = required | OPTIONAL_KEYS.get(event, set())
                assert required <= keys <= allowed, f"{label}: {event} carries {sorted(keys ^ required)}"
                seen.add(event)
    assert seen == set(EVENT_KEYS) | {"run_summary"}, f"events missing from the run: {sorted(set(EVENT_KEYS) - seen)}"


def test_golden_run(recorded):
    actual = {"traces": mask(recorded["traces"]), "console": mask(recorded["console"])}
    if os.environ.get("UPDATE_GOLDEN"):
        header = {"_about": ABOUT, "_recorded_from": revision(),
                  "_masked": ["ts", "latency_ms", "elapsed_s", "paths under the repository root",
                              "trace file names", "durations"]}
        GOLDEN.write_text(json.dumps({**header, **actual}, indent=1, ensure_ascii=False) + "\n",
                          encoding="utf-8")
        pytest.skip("golden file re-recorded; read its diff before committing")
    expected = json.loads(GOLDEN.read_text(encoding="utf-8"))
    expected = {key: expected[key] for key in actual}
    if actual != expected:
        ACTUAL.write_text(json.dumps(actual, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        pytest.fail(f"the run differs from {GOLDEN.name}; compare with\n"
                    f"    diff {ACTUAL.name} {GOLDEN.name}\n"
                    f"If the change is intended: UPDATE_GOLDEN=1 .venv/bin/python -m pytest {Path(__file__).name}",
                    pytrace=False)
