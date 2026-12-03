# loolaharness

A Python coding agent that loads tools on demand and compacts long conversations. [agent2.py](agent2.py) implements both features. [agent.py](agent.py) is the original bash-only agent.

## Run locally

Requires `uv`, `make` and an OpenAI-compatible endpoint with tool calling. The smoke tests use a local mock server and need no API key.

```bash
make setup
make test
```

For a live run, copy [.env.example](.env.example) to `.env` and set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`. Run against a disposable checkout. The bash tool executes with the current user's permissions.

```bash
.venv/bin/python agent2.py "Fix the failing tests" --workdir /path/to/checkout
```

If the project has a full-suite command, set `TEST_COMMAND` to it. The harness records its exit status and checks whether the project files have changed since that run. A passing subset cannot mark the full suite as verified.

## How it works

**Dynamic loading.** The first request exposes two tools, `bash` and `load_tools`. The system prompt lists the other tools by name and short description. For example, `load_tools(names=["read_file", "edit_file"])` exposes both schemas on the next turn. They stay available for the rest of the run. Each `skills/*/SKILL.md` gets its own tool, which returns the skill text when called.

**Context compaction.** By default, compaction starts at 80% of the configured window. It aims to bring the entire next request below 80% of that trigger (2,400 estimated tokens for a 3,000-token trigger). The budget includes system instructions, active schemas, the task, status and summary. Recent turns are kept whole when space permits. An oversized turn goes to the summarizer with all its tool responses. If a summary hits its output limit, the harness retries once with a shorter prompt. If the summary fails, the assembled request is too large, or the task alone exceeds the target, the harness retains the history and shortens tool output. Each compaction records the estimate, target and outcome in the trace.

## Benchmark results

One run per row with `deepseek-flash`. The [grader](benchmarks/grade.py) runs the fixture tests independently and checks protected files. Input and output tokens are totals across all model calls, including summarization. The calculator rows predate final verification. The [inventory control and previous compact run](benchmarks/runs/20261203T105457Z-63302/results.json) used the same fixture and model as the [new compact run](benchmarks/runs/20261203T105955Z-63898/results.json). Only the compact mode was rerun after the budgeting change.

| Task | Mode | Tests passed | Turns | Input tokens | Output tokens | Compactions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fix a calculator | Static tools, compaction off | 8/8 | 7 | 21,280 | 1,637 | 0 |
| Fix a calculator | Dynamic tools, compaction on | 8/8 | 7 | 14,412 | 1,301 | 0 |
| Implement inventory from [SPEC.md](benchmarks/longrange_project/SPEC.md) | Dynamic tools, compaction off | 31/31 | 8 | 42,383 | 4,154 | 0 |
| Same inventory task | Dynamic tools, compaction on | 31/31 | 19 | 110,457 | 17,210 | 5 |

On the calculator task, the first request went from 9 schemas and 1,330 input tokens to 2 schemas and 770. The dynamic run used `bash` for all six tool calls. It never needed to load another tool.

The inventory run used 127,667 total tokens (174.3% more than the saved control’s 46,537). The previous compact run used 31,473. At a 3,000-token trigger, 5 of 5 compactions met the 2,400-token target by the harness estimate. The harness accepted 4 model summaries. Provider usage was within the target on four of the five following requests. On turn 6 the provider counted 4,275 input tokens against a local estimate of 1,439. The harness reported `verified_at_finish=true`; the independent grade was 31/31. A single run does not establish a typical token cost.

To repeat both comparisons with your endpoint, run the following from the repository root.

```bash
make benchmarks MODES=static,dynamic
make benchmark-longrange
```

Each mode gets a fresh fixture. The runner writes scores and token counts to `benchmarks/runs/<run>/results.json` and v2 traces to `benchmarks/runs/<run>/<mode>/traces/`.

## Design questions

**How do we preserve the prompt cache?** Most turns only append messages. The system prompt stays fixed and active schemas keep their registry order. Loading a tool changes the schema list. Compaction rewrites the first user message. The provider can reuse the identical prefix up to the first changed token. The actual hit count depends on the provider and is recorded in `cached_tokens` when available. A fixed dispatcher schema with tool descriptions returned as tool results would also keep the schema prefix stable across loads.

**Who handles errors?**

- **The model** can correct invalid arguments, load a missing tool, or adjust a file path or edit that did not match. Failed commands return their exit code and output so the model can choose the next action.
- **The harness** enforces shell timeouts and reports them to the model. For model API calls it retries connection errors, HTTP 429 and 5xx up to three attempts total. A context overflow triggers one compaction and retry when enabled. An authentication failure on the main request ends the run.
