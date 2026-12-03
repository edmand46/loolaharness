# loolaharness

Two coding-agent baselines talking to any OpenAI-compatible `/chat/completions` endpoint:

| File | What it is |
| --- | --- |
| `agent.py` | v1: minimal loop, one `bash` tool. Historical reference point. |
| `agent2.py` | v2: benchmark baseline — full toolset with **dynamic loading** and **context compaction**. |

## Setup

```bash
uv venv --python 3.13
uv pip install -r requirements.txt
cp .env.example .env   # fill in your endpoint, key, model
```

Run through the venv interpreter (no activation needed):

```bash
.venv/bin/python agent2.py "list the files in this directory"
```

## agent2

```bash
.venv/bin/python agent2.py "fix the failing test" --workdir /path/to/repo
```

| Flag | Values | Default | Meaning |
| --- | --- | --- | --- |
| `--tools` | `static`, `dynamic` | `dynamic` | Expose every schema on every request, or only a catalog plus `load_tools`. |
| `--compaction` | `on`, `off` | `on` | Elide old tool results and summarize older turns when context fills up. |
| `--workdir` | path | cwd | Workspace root; file tools reject paths outside it. |
| `--max-turns` | int | `200` | Safety cap on turns. |
| `--context-window` | int | `128000` | Token budget used to trigger compaction. |

### Toolset

Always available: `bash`. Deferred, loaded on demand via `load_tools(names=[...])`:
`read_file`, `write_file`, `edit_file`, `grep`, `glob`, `list_dir`, plus one
`skill_<name>` tool per skill found in `<workdir>/skills/*/SKILL.md`.

A skill is markdown with optional frontmatter; the catalog shows only `name` and
`description`, the body is returned when the tool is called:

```markdown
---
name: release-checklist
description: Steps to cut a release in this repo.
---

1. ...
```

### Context compaction

Triggers when the estimated context crosses `CONTEXT_WINDOW × COMPACT_AT` (default 80%):

1. old tool results are replaced with a short head/tail marker — free;
2. older turns are summarized by the model into the original task message. Whole
   turns are kept from the end while they fit in `KEEP_RECENT_RATIO` of the window
   (default 25%), so the result lands well below the threshold.

Two guards against a compaction loop (see *Benchmark* below for the run that
motivated them):

- **cooldown** — after a compaction the next one waits at least `COMPACT_MIN_TURNS`
  turns (default 3), even if the estimate is still over the threshold;
- **cheap summary** — the summarizer gets `max_tokens = clamp(5% of the window,
  512, 1024)` and at most 2× window characters of input, so it cannot outspend
  the task it is trying to save.

A summary failure or empty summary keeps the history (tool results stay elided)
instead of dropping context. If the provider reports a context overflow, the agent
compacts and retries once.

### Before/after benchmark

The two mechanisms are switchable independently, so the same task can be run with
identical prompts and toolset:

```bash
# before: everything exposed, no compaction
.venv/bin/python agent2.py "..." --tools static  --compaction off

# after: dynamic loading + compaction
.venv/bin/python agent2.py "..." --tools dynamic --compaction on
```

Each run ends with a machine-readable line:

```
RUN_SUMMARY {"status": "finished", "turns": 12, "tool_calls": 21,
             "prompt_tokens": 48210, "completion_tokens": 3904,
             "compaction_calls": 1, "elapsed_s": 84.2, ...}
```

Compare `status`, `total_tokens` and `tool_calls` between the two runs. Full JSONL
traces land in `traces/<utc>-<tools>-<compaction>-<pid>.jsonl` with one record per
LLM call, tool call and compaction, plus the final `run_summary`. `TRACE_DIR`
overrides the location.

## Benchmark

`make benchmarks` runs three modes on `benchmarks/sample_project` — a small
`calculator` package with five seeded defects (divide-by-zero, mean off-by-one,
slugify casing, CSV quoting, word count) and eight tests, three of which already
pass. The task:

> Fix all failing tests in this project. Run the tests to confirm they pass. Do not
> modify anything under tests/.

| mode | agent | config |
| --- | --- | --- |
| `baseline` | `agent.py` (v1) | bash-only, no usage accounting |
| `static` | `agent2.py` | `--tools static --compaction off` |
| `dynamic` | `agent2.py` | `--tools dynamic --compaction on` |

Each mode gets a fresh copy of the fixture; `benchmarks/grade.py` runs pytest and
zeroes the score if `tests/`, `pyproject.toml` or the public API were tampered with.
Per-run artifacts land in `benchmarks/runs/<utc>-<pid>/<mode>/` (`project/`, `traces/`,
`console.log`, `grade.json`) plus an aggregate `results.json`.

```bash
make benchmarks                        # all three modes
make benchmarks MODES=dynamic          # subset
make benchmarks BENCH_TASK="..."       # custom task
CONTEXT_WINDOW=6000 COMPACT_AT=0.5 make benchmarks MODES=dynamic   # stress compaction
```

### Primary results

Model `deepseek-flash`, default config (`CONTEXT_WINDOW=128000`, `MAX_TURNS=60`),
single run per mode — treat as indicative, not statistically significant.

| mode | status | turns | tool calls | tokens in/out | compactions | score | time |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| baseline | finished | 5 | 5 | — | — | 8/8 | 9.5s |
| static (all tools loaded) | finished | 7 | 14 | 21280/1637 | 0 | 8/8 | 13.0s |
| dynamic | finished | 7 | 6 | 14412/1301 | 0 | 8/8 | 11.5s |

Reading: all three solve the task. `dynamic` sends **2 schemas on the first call
vs 9** for `static` (770 vs 1330 prompt tokens) and ends **31% cheaper** in prompt
tokens, with fewer tool calls because `load_tools` batches schemas instead of the
model probing with `bash`. The `baseline` row has no token numbers by design (v1
does not read `usage`). Compaction never triggered at the default window — the
whole task fits in ~21k tokens — so this table measures tool loading only.

#### Compaction stress (small window)

`CONTEXT_WINDOW=6000 COMPACT_AT=0.5 make benchmarks MODES=dynamic`, same model.
This is the run that exposed a compaction loop and the fix for it:

| | before fix | after fix |
| --- | --- | --- |
| compactions | 34 in 36 turns (every turn) | 1 in 6 turns |
| tokens spent on summaries | 41 580 | 913 |
| total tokens | ~396k, aborted at 5 min | 17 821 |
| score | not reached | 8/8 |
| time | >300s | 13s |

Before the fix, four full turns were always kept, and at a 3000-token threshold
they were themselves larger than the threshold — compaction could never get under
it and fired every turn, with the summarizer outspending the task 12×. Now the
kept tail is sized in tokens, a cooldown applies, and the summary budget is
clamped to the window. Cooldown lines (`— cooldown, N turn(s) left`) in
`console.log` show it working.

### Context retention (long-range fixture)

`make benchmark-longrange`. The fixture is an 8-module `inventory` package to
implement from `SPEC.md` (31 tests, 23 facts that exist **only** in the spec and
are required by tests the agent reaches last). Two modes on the same agent:

| mode | config | what it measures |
| --- | --- | --- |
| `compact` | `--compaction on`, `CONTEXT_WINDOW=6000 COMPACT_AT=0.5` | compaction every 3–4 turns |
| `oracle` | `--compaction off`, `CONTEXT_WINDOW=200000` | the same task with nothing lost |

`benchmarks/analyze_compaction.py <run>/<mode>` scores every summary the run
wrote against the 23 spec facts (**recall**) and counts how often the agent
re-read `SPEC.md` / `tests/` after a compaction — the behavioural sign that it did
not trust the summary.

#### What the benchmark found (and fixed), in order

| # | Finding [[Observed]] | Fix |
| --- | --- | --- |
| 1 | Summaries had **9–22% recall**: `_compact` elided tool output *before* handing it to the summarizer, so the spec was already gone when it was asked to preserve it. | Summarize from the full prefix; elide only as fallback. |
| 2 | On the 2nd+ compaction the summarizer was **not shown the previous summary** and new summaries were appended, not merged (`[2:cut]` skipped `messages[1]`). | Summarize `messages[1:cut]`; new summary replaces the old one. |
| 3 | **100% of summarizer calls ended `finish_reason=length`** (44/44). The cut-off text was accepted as a summary — 62-char fragments that looked complete. | `length` → one retry with a terse prompt at the same budget; `length` again or empty → fallback to elide, history kept. Counters `summarizer_calls`, `summary_length_retries`, `summary_fallbacks` in `run_summary`. |
| 4 | A main-loop reply that hit `max_tokens` without a tool call was treated as **"finished"** (one run scored 0/31 with stubs untouched). | `finish_reason=length` → nudge to continue (up to `MAX_TRUNCATION_PROMPTS`), `MAX_OUTPUT_TOKENS` default 8192. |
| 5 | After compaction the model **re-reads `SPEC.md` 7–11 times** and keeps verifying instead of finishing. | Not fixed — measured. This is the real cost of compaction, see below. |

#### Results after fixes

Model `deepseek-flash`, one run each (indicative).

| mode | score | turns | tokens in/out | compactions | summary recall | SPEC re-reads |
| --- | --- | --- | --- | --- | --- | --- |
| oracle | 31/31 | 9 | 57585/4312 | 0 | — | 0 |
| compact | 31/31 | 34 | 224127/26742 | 11 | 0.65 mean, 0.83–0.87 late | 7 |

Both solve the task, so **nothing is lost that the model cannot recover from
files** — but compaction costs **4.4× the tokens**. The summaries now carry
most spec facts (recall 0.09→0.65; the first summary of a run is still weak because
there is little to summarize yet), 8 of 9 cut-off summaries were rescued by the
retry, and 1 fell back to elide. The remaining gap is behavioural: with a 6000-token
window the model re-reads sources and re-verifies after each compaction. Finding 5
is the next lever — a "tests are green, stop" rule and/or a larger window.

### Refreshing the numbers

```bash
make benchmarks                                                  # new benchmarks/runs/<utc>-<pid>/results.json
CONTEXT_WINDOW=6000 COMPACT_AT=0.5 make benchmarks MODES=dynamic  # stress row
make benchmark-longrange                                          # compact vs oracle on the long-range fixture
.venv/bin/python benchmarks/analyze_compaction.py benchmarks/runs/<run>/compact
```

Copy the printed table into *Primary results*. For a fair comparison run each mode
three times and report the median — `run.py` does not do that yet.

## Config

Loaded from `.env` next to the script; real environment variables take precedence.

| Variable | Required | Default | Meaning |
| --- | --- | --- | --- |
| `LLM_BASE_URL` | yes | — | Base URL including `/v1` |
| `LLM_API_KEY` | yes | — | Bearer token |
| `LLM_MODEL` | yes | — | Model id sent in the request |
| `LLM_TIMEOUT` | no | `120` | HTTP timeout in seconds |
| `BASH_TIMEOUT` | no | `120` | Per-command timeout in seconds |
| `MAX_TURNS` | no | `1000` (v1) / `200` (v2) | Turn cap |
| `AGENT_TOOLS` | no | `dynamic` | v2 only: `static` or `dynamic` |
| `AGENT_COMPACTION` | no | `on` | v2 only: `on` or `off` |
| `CONTEXT_WINDOW` | no | `128000` | v2 only: compaction budget in tokens |
| `COMPACT_AT` | no | `0.8` | v2 only: trigger ratio |
| `KEEP_RECENT_RATIO` | no | `0.25` | v2 only: share of the window kept verbatim after a summary |
| `COMPACT_MIN_TURNS` | no | `3` | v2 only: cooldown between compactions |
| `MAX_TOOL_OUTPUT` | no | `20000` | v2 only: chars of a tool result sent to the model |
| `TRACE_DIR` | no | `./traces` | v2 only: JSONL trace directory |

`.env` is gitignored.

## Tests without an API key

```bash
.venv/bin/python test_smoke.py    # v1
.venv/bin/python test_smoke2.py   # v2
```

Both start a local mock OpenAI-compatible server and run the real agent end-to-end.
`test_smoke2.py` additionally checks dynamic vs static exposure, skill loading,
compaction, tool-call/result pairing, token accounting and trace consistency.
