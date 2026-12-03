# Handoff — loolaharness

State at hand-off: **one test is red for a known one-line reason** (see §1). Everything
else passes. Last work in progress: making compaction summaries preserve SPEC facts.

Read order: §1 (do this first) → §2 (what this is) → §5 (findings) → §6 (pending).

---

## 1. Do this first — the red test

`make test` → `test_smoke2.py` fails at `scenario_compaction` with
`expected one summarizer call, got []`.

**Root cause (confirmed by trace, not guessed):** `agent2.py` got a new
`COMPACT_SYSTEM_PROMPT` that starts with *"You are compacting a coding-agent session…"*,
but `test_smoke2.py` still has

```python
SUMMARY_SYSTEM_MARKER = "summarizing a coding-agent session"   # test_smoke2.py, ~line 14
```

The mock server uses that marker to recognise a summarizer request and answer with
`"SUMMARY: …"`. With the old marker it no longer matches, so the mock returns the next
scripted *tool-call* message instead → `content` is empty → `_summarize` returns `None`
→ `_compact` falls into the `elide-only` fallback → the test finds zero summarizer calls.
Trace evidence: `('llm', purpose='compaction')` immediately followed by
`('compaction', strategy='elide-only')`.

**Fix:** change the marker to `"compacting a coding-agent session"` in `test_smoke2.py`
(also used by `analyze_compaction.py`? — no, it has its own regexes). Then `make test`
should be green again. Nothing in `agent2.py` is actually broken by this.

After that, re-run the long-range series (§6, step 2) — the new summariser has
**not yet been measured** on a real model.

---

## 2. What this project is

Two single-file coding agents against any OpenAI-compatible `/chat/completions`
endpoint, plus a benchmark harness. All Python 3.13 in `.venv/` (uv). Deps:
`requests`, `python-dotenv`; dev: `pytest`.

| Path | Role |
| --- | --- |
| `agent.py` | **v1** — bash-only loop. Frozen historical baseline. Do not edit. |
| `agent2.py` | **v2** — benchmark baseline: tool registry, dynamic tool/skill loading, context compaction, token accounting, JSONL traces, truncation recovery. ~930 lines. |
| `test_smoke.py` / `test_smoke2.py` | Offline tests; spin up a mock OpenAI server and run the real agent end-to-end. No API key needed. |
| `benchmarks/run.py` | Runs fixtures × modes, copies a fresh project per mode, grades, writes `results.json`. |
| `benchmarks/grade.py` | pytest + tamper checks (hash of `tests/`, `SPEC.md`, `pyproject.toml`, `skills/`), per-test outcomes, `LOST` hints mapping failed test files to SPEC paragraphs. |
| `benchmarks/analyze_compaction.py` | For a run dir: per-summary **recall of SPEC facts** (23 regex facts) and how often the agent re-read SPEC/tests after a compaction. |
| `benchmarks/sample_project/` | Small fixture: `calculator`, 5 seeded defects, 8 tests (3 pass). |
| `benchmarks/longrange_project/` | Long-range fixture: `inventory` package, 7 stub modules, **31 tests, 0 pass on seed**, `SPEC.md` is the only source of several rules. |
| `benchmarks/longrange_reference/` | Reference solution for longrange (31/31). Used as oracle check; do not copy into the seed. |
| `benchmarks/runs/` | Outputs (gitignored). 16 runs so far. |
| `Makefile` | `setup`, `test`, `benchmarks` (`FIXTURE=`, `MODES=`, `BENCH_TASK=`), `benchmark-longrange`, `clean`. |
| `README.md` | Setup, flags, env vars, sample results. **Long-range results not yet written into it.** |

`.env` is **filled with real credentials** (DeepSeek, model `deepseek-flash`). Never
print it, never copy values into docs. It is gitignored; the directory is not a git
repo (nothing is committed anywhere).

---

## 3. agent2.py — design you must not break

**Config** (`Config`, env → CLI override): `LLM_*`, `BASH_TIMEOUT`, `MAX_TURNS` (200),
`MAX_OUTPUT_TOKENS` (8192), `MAX_TRUNCATION_PROMPTS` (3), `CONTEXT_WINDOW` (128000),
`COMPACT_AT` (0.8), `KEEP_RECENT_RATIO` (0.25), `COMPACT_MIN_TURNS` (3), `AGENT_TOOLS`
(`dynamic`), `AGENT_COMPACTION` (`on`), `MAX_TOOL_OUTPUT` (20000), `TRACE_DIR`.

**Tools.** One registry (`Tool` dataclass). Always exposed: `bash`, `load_tools`.
Deferred: `read_file`, `write_file`, `edit_file`, `grep`, `glob`, `list_dir`, plus one
`skill_<name>` per `<workdir>/skills/*/SKILL.md`. `--tools static` exposes all schemas
on every request; `dynamic` exposes only loaded ones and puts a one-line catalog in the
system prompt. Calling an unloaded tool returns an error string (counted in
`unloaded_tool_calls`), never raises. All paths are sandboxed to `--workdir`.
Tools return errors as strings so they go back to the model.

**Context estimate** `_estimate_context`: anchor = last real `usage.prompt_tokens`,
plus chars/4 for new messages, plus schema delta. Falls back to chars/4 when the
provider gives no `usage`.

**Compaction** `_maybe_compact` → `_compact`:
- Trigger: estimate ≥ `CONTEXT_WINDOW × COMPACT_AT`, or provider 400 "context too long"
  (`ContextOverflow` → forced compact + one retry).
- `_recent_cut`: keep whole turns from the end while they fit in
  `KEEP_RECENT_RATIO × window`; cut only at assistant-with-tool_calls boundaries.
- **Cooldown**: after any compaction, next one waits `COMPACT_MIN_TURNS` turns even if
  still over threshold. Console shows `— cooldown, N turn(s) left`.
- `cut ≤ 2` (nothing older than the last turn): elide tool results + count + cooldown
  (used to be a silent no-op → caused per-turn compaction).
- **New, uncommitted (this session)**: summarise from the **full** prefix first; elide
  only if the summary fails. Previously elide ran first, so the summariser saw
  already-truncated SPEC output and wrote "SPEC was elided, contents unknown".
- Summary budget: `max_tokens = clamp(8% window, 1024, 1500)`; `_flatten` keeps up to
  8000 chars per tool result and `max(6000, window×3)` chars total.
- Summary is injected into the task message under `[Context summary of earlier work]`.
- Compaction trace event now carries `turn`, `strategy`, `est_before/after`,
  `elided_tool_results`, and the **full `summary` text** (needed by
  `analyze_compaction.py`).

**Truncation recovery** (`_handle_truncation`): a reply with
`finish_reason=length` and no tool call is **not** a finished answer. The partial
reply is kept and a user nudge "continue, use smaller tool calls" is sent, up to
`MAX_TRUNCATION_PROMPTS` times (`truncated_replies` in `run_summary`).

**LLM layer**: 3 retries with backoff on connection errors/429/5xx; HTTP ≥400 →
`LLMError`; `usage` cached tokens tracked; `finish_reason` surfaced as
`usage["_finish_reason"]`.

**Trace contract** — `traces/<utc>-<tools>-<compaction>-<pid>.jsonl`:
`run_start` → `llm` (turn, purpose main|compaction, tokens, tools_exposed, latency,
finish_reason) / `tool` / `compaction` / `truncation` → `run_summary`. Last stdout
line is `RUN_SUMMARY {json}` — `benchmarks/run.py` parses that.

**Protocol invariant** (asserted in every test request): a `tool_calls` assistant
message is never separated from its `tool` results; after compaction the kept tail
starts on an assistant-with-tool_calls message.

---

## 4. How to run

```bash
make setup                      # uv venv + deps (already done)
make test                       # both smoke suites — currently 1 red, see §1
make benchmarks                 # sample fixture: baseline | static | dynamic
make benchmark-longrange        # longrange fixture: compact (6000×0.5) | oracle (off, 200k)
make benchmark-longrange MODES=compact
.venv/bin/python benchmarks/analyze_compaction.py benchmarks/runs/<run>/compact
.venv/bin/python benchmarks/grade.py --project <dir> --fixture longrange --list-tests
```

Modes (`benchmarks/run.py` `MODES`): `baseline`=agent.py; `static`=v2 static/off;
`dynamic`=v2 dynamic/on; `compact`=v2 dynamic/on with `CONTEXT_WINDOW=6000 COMPACT_AT=0.5`;
`oracle`=v2 dynamic/**off** with `CONTEXT_WINDOW=200000`. The runner puts `.venv/bin`
on `PATH`, loads `.env`, and passes `--workdir` to v2.

---

## 5. Findings so far (real model: deepseek-flash, single runs unless noted)

**Tool loading (sample fixture, default window — compaction never triggers):**

| mode | turns | tool calls | tokens in/out | score |
| --- | --- | --- | --- | --- |
| baseline (v1) | 5 | 5 | — (v1 reads no usage) | 8/8 |
| static | 7 | 14 | 21280/1637 | 8/8 |
| dynamic | 7 | 6 | 14412/1301 | 8/8 |

Dynamic sends 2 schemas on call 1 vs 9 (770 vs 1330 prompt tokens) → −31% prompt tokens.

**Compaction loop (fixed):** at 6000×0.5 the old code compacted **34 times in 36
turns**, 41 580 tokens on summaries vs 3 402 useful, run aborted. Causes: fixed
`KEEP_RECENT_TURNS=4` kept turns larger than the threshold; `cut≤2` was a silent
no-op; summary `max_tokens=1024` = 17% of a 6000 window. After the fix: 1 compaction
in 6 turns, 913 summary tokens, 17 821 total, 8/8.

**Truncation (fixed):** one long-range run scored **0/31** in 4 turns because the
model wrote the whole package in one bash heredoc, hit main-loop `max_tokens=4096`
(`finish_reason=length`), and the loop treated a text-only reply as "finished".
Fixed by `MAX_OUTPUT_TOKENS=8192` + `_handle_truncation`.

**Long-range context retention (4 compact runs after the truncation fix, before the
summarise-before-elide change):** all **31/31**, compactions 1–4 per run, 25–59 s.
Oracle (no compaction): 31/31, 10 turns, 85 820 in / 8 328 out.

**But summaries themselves lose almost everything** — `analyze_compaction.py` on those
runs: **mean recall 9–22% of 23 SPEC facts**, summaries 239–1565 chars, most hit
`finish_reason=length`. Score stayed 31/31 only because the model **re-read SPEC.md
2–6 times and tests/ once after each compaction**. Works while the source is a file on
disk; facts with no file to re-read (decisions, intermediate results, errors) would be
lost. Root causes, in order of impact:
1. elide ran **before** summarisation → summariser saw a 300-char head of SPEC and
   honestly reported "elided, unknown" (now fixed in code, unmeasured);
2. summary prompt asked for "what was done", not "what the sources said" (now fixed:
   "Source facts" section first, then "Progress");
3. summary budget too small for a 6000 window (now 1024–1500 tokens).

---

## 6. Pending work (in priority order)

1. **Fix the test marker** (§1), confirm `make test` green. Do not touch `agent.py`.
2. **Re-run the long-range series with the new summariser** — at least 4× `compact`
   plus 1 `oracle` — then `analyze_compaction.py` on each. The question to answer:
   did summary recall move from ~15% toward >50%, and did SPEC re-reads drop? If
   recall is still low, check `finish_reason` on `llm` events with
   `purpose=compaction` — if `length`, the budget is still too small; if `stop` with
   low recall, the prompt needs work.
3. **Write long-range results into `README.md`** (new "Context retention benchmark"
   section: fixture description, compact vs oracle table, recall table, the
   truncation finding, how to refresh numbers). README currently ends with the
   sample results and the compaction-stress before/after table only.
4. Optional: `--repeat N` + median in `run.py`; cost in USD alongside tokens; a grid
   over `KEEP_RECENT_RATIO` / `COMPACT_MIN_TURNS` (both tuned on one stress run).
5. Unverified: some self-hosted OpenAI-compatible servers reject history
   `tool_calls` whose tool is absent from the current `tools` array (OpenAI and
   DeepSeek accept it). Check on the first run against such a provider.

Todo list in the session tool: #13 "Run compaction vs oracle and analyze traces" is
`in_progress` (step 2 above), #14 "Record results in README" is `pending` (step 3).

---

## 7. Gotchas

- **Mock mutates scripted messages**: `Handler.do_POST` now copies (`dict(...)`)
  before `pop("_finish")`; earlier a shared dict lost its `_finish` and a scenario
  silently degraded. Keep passing fresh dicts in scripts.
- `[dict(x)]*5` is five references to one dict — same trap.
- `KEEP_RECENT_RATIO` is in tokens of the window, not a turn count; with small tool
  outputs many turns fit, so "compaction did not shrink history" asserts must compare
  `est_after < est_before`, not message counts.
- `benchmarks/runs/` holds 16 runs with real traces (contain the task text and tool
  output, no secrets). `make clean` wipes it.
- `pyproject.toml` inside fixtures is protected by the grader's hash; `pytest` cache is
  excluded from the hash (`-p no:cacheprovider`).
- `agent2.py` compiles under `from __future__ import annotations`; `list[...]`/`X | None`
  hints are fine on 3.13.
