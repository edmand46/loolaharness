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
(`dynamic`), `AGENT_COMPACTION` (`on`), `MAX_TOOL_OUTPUT` (20000), `TRACE_DIR`,
`SUMMARY_THINKING` (`on`; `off` = ask the provider to skip hidden reasoning on summary
calls), `TEST_COMMAND` (opt-in full-suite command for verification).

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
- **The newest turn is never summarised or elided away.** It is the model's own request
  for output it has not read yet (compaction runs before the next LLM call), so it
  survives whole. Only a forced compaction may drop it, and only when it cannot fit in
  the window on its own. Before this rule a budgeted compaction kept 0 recent messages
  in 3 of 5 compactions of run 63898 and the model re-read SPEC.md five times.
- `target = window × COMPACT_AT × 0.8` is best-effort: met without the newest turn, or
  reported as missed. Trace `reason`: `within_target`, `last_turn_exceeds_target`,
  `fixed_prefix_exceeds_target`, `no_older_turns`, `summary_unavailable`,
  `summary_exceeds_target`; also `kept_last_turn`, `summary_budget`, `target_met`.
- `_recent_cut(available)`: whole turns from the end, the newest always; more while they
  fit in `available` and in `KEEP_RECENT_RATIO × window`. Cut only at assistant messages.
- **Cooldown**: after any compaction (forced ones too), the next one waits
  `COMPACT_MIN_TURNS` turns even if still over threshold. Console shows
  `— cooldown, N turn(s) left`.
- Summarise the **full** older prefix (`messages[1:cut]`, so the previous summary is
  merged); elide older results only when no summary is accepted.
- `_summarize(prefix, max_tokens)`: `max_tokens = clamp(8% window, 1024, 1500)` caps the
  summary's **visible** size (accepted up to 2×). The call itself gets
  `max(3072, 2 × max_tokens)` output tokens: providers bill hidden reasoning as output
  (deepseek-flash spent ~600 of ~1000 completion tokens per summary on it, and all of
  1024 in 10 of 22 attempts → `finish_reason=length` with 0–400 visible characters).
- Two attempts. `length` or a tool invocation → one retry with the other prompt
  (`SUMMARY_PROMPTS`: main, terse); a prompt that was cut goes second from then on. Cut
  again, a second tool invocation or empty → None. A reply that is a tool invocation
  (`SUMMARY_CALL_MARKUP`, `finish_reason=tool_calls`) is never accepted as a summary.
- `SUMMARY_THINKING=off` sends `{"thinking": {"type": "disabled"}}` on summary calls
  (opt-in; a provider that rejects it is asked once more without it). The A/B on
  deepseek-flash favoured the default: 20.5 vs 19.5 of 23 SPEC facts kept, SPEC re-read
  once vs twice, 48k vs 62k tokens per run.
- Summaries end with `NEXT: …`; only that line (`next_step_hint`) is quoted in the
  status line. `_flatten` keeps up to 8000 chars per tool result and
  `max(6000, window×3)` chars total.
- Summary is injected into the task message under `[Context summary of earlier work]`.
- Compaction trace event carries `turn`, `strategy`, `reason`, `est_before/after`,
  `elided_tool_results`, `kept_last_turn` and the **full `summary` text** (needed by
  `analyze_compaction.py`). `summary_attempt` events carry the reply's first 300 chars.

**Truncation recovery** (`_handle_truncation`): a reply with
`finish_reason=length` and no tool call is **not** a finished answer. The partial
reply is kept and a user nudge "continue, use smaller tool calls" is sent, up to
`MAX_TRUNCATION_PROMPTS` times (`truncated_replies` in `run_summary`).

**LLM layer**: 3 retries with backoff on connection errors/429/5xx; HTTP ≥400 →
`LLMError`; `usage` cached tokens tracked; `finish_reason` surfaced as
`usage["_finish_reason"]`. `reasoning_tokens` (`completion_tokens_details`) is tracked
separately in `llm` events and `run_summary`: it is output the provider bills but never
returns (DeepSeek `reasoning_content`).

**Verification** (`VerificationTracker`, opt-in via `TEST_COMMAND`): `is_test_command`
matches the command however the model spells it — any interpreter that resolves to the
configured one (`python`, `python3`, another path to the same binary), a leading
`cd <workdir> &&`, `2>&1`/`2>/dev/null`, and a trailing `| tail/head [-n] N`. Extra
pytest arguments or any other command in the chain do not count (a passing subset must
not verify the full suite). On a match the harness runs the canonical command and the
model gets head and tail of its output (`clip_text`), so pytest's counts survive.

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

**Compaction cost, re-measured (`--repeat 5`, final code, run `20261203T120956Z-70679`):**
compact median **45 167** tokens (33 353–83 219) vs oracle **52 899** (23 682–64 008),
all 10 runs 31/31, median 7 turns each. Compaction itself: median 12 704 tokens and 2
compactions per run (run 63898: 54 164 and 5). Summaries accepted 11/11, mean recall
**20.5/23**, every one ends with `NEXT:`; SPEC read twice per run (oracle: once). Three
defects made up the published +174%: unread turns dropped by the budgeted compaction,
output budgets eaten by billed reasoning, tool-call replies accepted as summaries.
A/B `SUMMARY_THINKING` (5 compact runs each): off = 19.5/23 facts, 2 SPEC re-reads,
62 197 tokens/run (`…115958Z-69694`); on = 20.5/23, 1, 48 208 (`…120433Z-69693`) — keep
the default. Ranges of the two modes overlap: compaction now costs about what its
absence costs.

---

## 6. Pending work (in priority order)

1. **Fix the test marker** (§1), confirm `make test` green. Do not touch `agent.py`.
   *Done: both suites are green (24 checks in `test_smoke2.py`, 3 in `test_smoke.py`); §1 is history.*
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
4. Optional: cost in USD alongside tokens; a grid over `KEEP_RECENT_RATIO` /
   `COMPACT_MIN_TURNS` (both tuned on one stress run). `--repeat N` is done:
   `make benchmark-longrange REPEATS=5` writes `<mode>-<k>/` and a per-mode overview.
6. Cheap, not done yet: scrub `LLM_*` from the environment of every bash command the
   model runs (`_exec_bash` inherits `os.environ`, so `env` prints the API key); nudge
   the model two turns before `max_turns` instead of stopping cold (dreeft does this).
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
- Single runs are noise: 13 compact runs of one code version ranged 30k–311k tokens.
  Compare medians of `--repeat 5`, never one run against one run.
- `finish_reason=length` with almost no visible text is hidden reasoning eating
  `max_tokens`, not a verbose answer: check `reasoning_tokens` before blaming the prompt.
- `benchmarks/runs/` holds 16 runs with real traces (contain the task text and tool
  output, no secrets). `make clean` wipes it.
- `pyproject.toml` inside fixtures is protected by the grader's hash; `pytest` cache is
  excluded from the hash (`-p no:cacheprovider`).
- `agent2.py` compiles under `from __future__ import annotations`; `list[...]`/`X | None`
  hints are fine on 3.13.
