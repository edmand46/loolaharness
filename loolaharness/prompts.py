"""Every text the harness composes for the model: the system prompt, the summariser's
prompts, the markers that structure the task message and the notices that ask the model to
change course. Tool results are composed next to their tools.

These strings are behaviour. The published benchmarks were measured with exactly this
wording, and the offline tests recognise a summariser request by the first line of
`COMPACT_SYSTEM_PROMPT`. Change them deliberately, and measure again.
"""
from __future__ import annotations

import re
from typing import NamedTuple

SUMMARY_MARKER = "[Context summary of earlier work]"
STATUS_MARKER = "[Status at last compaction]"

_SYSTEM_PROMPT = """\
You are a coding agent working inside {workdir}.

You have one always-available tool: `bash` — it runs shell commands and returns stdout/stderr.
Workflow:
1. Plan what needs to be done.
2. Inspect files before editing.
3. Use `edit_file` for precise changes and `write_file` for new files.
4. Verify your work (tests, build, linters) before finishing.
5. Finish with a regular message and no tool call.

Rules:
- Paths are relative to the workspace root; anything outside it is rejected.
- Never run interactive commands; they will hang and time out.
- Use small targeted commands — tool output may be truncated.
- If a `[Status at last compaction]` line says the tests are green and the code has
  not changed since, the task is in a verified state: do NOT re-read files or re-run
  tests out of caution — finish, or continue only with the next step it names.
- Be concise. Explain what you are about to do before each command."""

_DYNAMIC_TOOLS = """

Tool schemas are NOT loaded yet. A short catalog is below. To enable tools, call
`load_tools` with their names; the full schemas become callable on the next turn.
Calling a tool that is not enabled returns an error.

Tool catalog:
"""


def system_prompt(workdir, deferred: list[tuple[str, str]] | None) -> str:
    """The prompt every run starts with. `deferred` lists the tools the model has to load
    first, as (name, description); None in static mode, where every schema is exposed
    from the start."""
    prompt = _SYSTEM_PROMPT.format(workdir=workdir)
    if deferred is None:
        return prompt
    return prompt + _DYNAMIC_TOOLS + "\n".join(f"- {name} — {description}" for name, description in deferred)


COMPACT_SYSTEM_PROMPT = """\
You are compacting a coding-agent session so it can continue with less context.
You have no tools here: answer with plain text only, never a tool invocation.
If the conversation already contains an earlier summary (under "[Context summary
of earlier work]"), MERGE it with what happened since into ONE handover: keep
what is still relevant, add the new, drop only what is clearly obsolete.

Two sections, in this order.

1. **Critical facts** — copy these EXACTLY (numbers, formats, regexes, codes,
   names), because they cannot be recovered later from the files:
   - constants, limits, thresholds, magic values;
   - formats: strings, regexes, error messages, error codes, naming rules;
   - boundary and edge-case rules (what is allowed / rejected, ordering, ties);
   - rejected alternatives and WHY they were rejected;
   - errors hit and the workaround that fixed them;
   - agreements with the user (constraints on what may be changed).
   Anything else that lives in a file needs only a pointer: `path — section/line —
   what it covers`. Never invent; if a result was elided and you never saw it, say so.

2. **Progress** — one line per file touched: `path — what was done there`;
   the last command run and its outcome.

End with one line `NEXT: <the next concrete step>`. The harness quotes that line
verbatim above the task, so put nothing else on it.

No preamble, no restating the task, no copying config files, at most 50 lines.
Dense bullet points."""

COMPACT_RETRY_SYSTEM_PROMPT = """\
You are compacting a coding-agent session so it can continue with less context.
Your previous summary was cut off by the output limit. Write it again, HARD CAP
250 words, plain text only, never a tool invocation. Only: (1) critical facts that cannot be recovered from files — exact
values, formats, boundaries, rejected options + why, errors + fixes, user
constraints — as terse bullets; file paths for everything else; (2) one line per
touched file. Last line: `NEXT: <the next concrete step>`. No preamble, no task
restatement, no prose."""


class SummaryPrompt(NamedTuple):
    text: str
    label: str     # how the trace names it: "main" or "terse"


# The second is the fallback when the first comes back cut off or as a tool invocation.
SUMMARY_PROMPTS = (SummaryPrompt(COMPACT_SYSTEM_PROMPT, "main"),
                   SummaryPrompt(COMPACT_RETRY_SYSTEM_PROMPT, "terse"))

# Some endpoints return tool invocations as text even when the request has no tools.
SUMMARY_CALL_MARKUP = re.compile(
    r"^\s*<(?:[｜|]{1,2}DSML[｜|]{1,2}\s+(?:calls|tool_calls?|invoke)\b|tool_calls?\b)",
    re.IGNORECASE | re.MULTILINE,
)

# The only line of a summary the harness may quote as "the next step".
NEXT_STEP_LINE = re.compile(
    r"^\s*(?:[-*]\s*)?(?:\*\*)?next(?:\s+step|\s+action)?\b[^\n]*?[:—–-]\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def next_step_hint(summary: str) -> str:
    """The summariser's own `NEXT:` line, if it wrote one; anything else would be a guess."""
    lines = NEXT_STEP_LINE.findall(summary)
    return lines[-1].strip().strip("*`") if lines else ""


# --- notices: what the harness says when it sends the model back to work -------------

TRUNCATION_NOTICE = ("Your last reply was cut off at the maximum output length before it was "
                     "complete. Continue from where you stopped. Prefer several smaller tool calls "
                     "(e.g. one write_file per module) over one large command.")

TESTS_FAILED_NOTICE = "The configured test command did not pass. Check the output and fix the issue."
TREE_CHANGED_NOTICE = "The tree changed during the test run. A passing run on unchanged files is still needed."
