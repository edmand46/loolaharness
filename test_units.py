"""Unit tests for the package's pure functions: no server, no agent."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from loolaharness.compaction import Compactor, elide_tool_results, flatten, recent_cut, summary_budget
from loolaharness.config import Config, ConfigError
from loolaharness.llm import Reply, Usage, assistant_message, tool_message, user_message
from loolaharness.prompts import STATUS_MARKER, next_step_hint, system_prompt
from loolaharness.reporting import Reporter
from loolaharness.text import clip_text, estimate_messages, estimate_tokens, truncate_line
from loolaharness.tools import Workspace, parse_skill
from loolaharness.verification import VerificationTracker, parse_pytest_summary


def bash_turn(call_id: str, result: str) -> list[dict]:
    """One whole turn: the model calls bash, the harness answers."""
    call = [{"id": call_id, "type": "function", "function": {"name": "bash", "arguments": "{}"}}]
    return [assistant_message(None, call), tool_message(call_id, result)]


# --- text -------------------------------------------------------------------------------

def test_clip_text_keeps_short_text_and_the_ends_of_long_text():
    assert clip_text("short", 500) == "short"
    clipped = clip_text("a" * 2000 + "END", 500)
    assert clipped.startswith("a") and clipped.endswith("END") and "chars clipped" in clipped
    assert len(clipped) < 500


def test_clip_text_keeps_the_head_alone_when_the_limit_leaves_no_room_for_a_tail():
    # 100 * 0.7 = 70 characters of head; 100 - 70 - 60 leaves nothing for a tail. This used
    # to return the whole text after the marker, because text[-0:] is the whole text.
    assert clip_text("a" * 500 + "END", 100) == "a" * 70 + "\n...[433 chars clipped]...\n"


def test_truncate_line_marks_the_cut_with_an_ellipsis():
    assert truncate_line("short", 10) == "short"
    assert truncate_line("x" * 300, 160) == "x" * 159 + "…"


def test_estimate_tokens_is_never_zero():
    assert estimate_tokens("") == 1
    assert estimate_tokens("x" * 8) == 2


def test_estimate_messages_counts_framing_and_content():
    assert estimate_messages([user_message("x" * 8)]) == 4 + 2
    assert estimate_messages([{"role": "assistant", "content": None}]) == 4


# --- prompts ----------------------------------------------------------------------------

def test_next_step_hint_quotes_the_last_next_line_only():
    summary = "facts...\n- **Next step:** write tests\nNEXT: run them\n"
    assert next_step_hint(summary) == "run them"
    assert next_step_hint("no hint here") == ""


def test_system_prompt_lists_deferred_tools_only_when_asked():
    static = system_prompt(Path("/w"), None)
    assert "Tool catalog:" not in static
    assert "coding agent working inside /w" in static
    dynamic = system_prompt(Path("/w"), [("grep", "Search files."), ("glob", "Find files.")])
    assert dynamic.startswith(static)
    assert dynamic.endswith("Tool catalog:\n- grep — Search files.\n- glob — Find files.")


# --- compaction: the pure parts ---------------------------------------------------------

def test_recent_cut_keeps_whole_turns_from_the_end_and_never_drops_the_newest():
    history = ([user_message("task")] + bash_turn("a", "x" * 4000) + bash_turn("b", "y" * 4000)
               + bash_turn("c", "z" * 10))
    newest = estimate_messages(history[-2:])
    # Room for exactly the newest turn: it survives even though it is all that fits.
    cut = recent_cut(history, available=newest, preferred=10**6)
    assert cut == len(history) - 2 and history[cut]["role"] == "assistant"
    # Room for two: the cut moves back to the previous turn's assistant message.
    two = newest + estimate_messages(history[3:5])
    assert recent_cut(history, available=two, preferred=10**6) == 3
    # The tail ratio caps what is kept however much room there is.
    assert recent_cut(history, available=10**6, preferred=newest) == len(history) - 2


def test_elide_tool_results_shortens_only_long_results_in_place():
    history = [user_message("task")] + bash_turn("a", "A" * 2000) + bash_turn("b", "short")
    history.append(tool_message("c", "[tool result elided: 9 chars]\nold"))
    assert elide_tool_results(history, 1, len(history)) == 1
    assert history[2]["content"].startswith("[tool result elided: 2000 chars]")
    assert "AAAA" in history[2]["content"]
    assert history[4]["content"] == "short"
    assert history[5]["content"] == "[tool result elided: 9 chars]\nold"


def test_flatten_names_the_speaker_and_caps_tool_output():
    history = [user_message("do it")] + bash_turn("a", "x" * 9000) + [assistant_message("done")]
    lines = flatten(history).split("\n")
    assert lines == ["USER: do it", "TOOL CALL bash: {}", "TOOL RESULT: " + "x" * 8000, "ASSISTANT: done"]


def test_summary_budget_is_clamped_to_the_window():
    assert summary_budget(6000) == 1024        # a small window still gets a readable summary
    assert summary_budget(16000) == 1280       # eight percent of the window
    assert summary_budget(128000) == 1500      # a large window does not get an endless one


def test_compaction_quotes_a_long_next_hint_as_one_line(tmp_path):
    cfg = Config(base_url="http://x", api_key="k", model="m", workdir=tmp_path, trace_dir=tmp_path / "traces",
                 context_window=6000, compact_at=0.5, keep_recent_ratio=0.02)

    class Summariser:
        def complete(self, messages, tools, max_tokens, purpose):
            return Reply("facts.\nNEXT: " + "do the thing, " * 20, [], Usage(finish_reason="stop"))

    history = ([{"role": "system", "content": "s"}, user_message("task")]
               + bash_turn("a", "x" * 100) + bash_turn("b", "y" * 100))
    compactor = Compactor(cfg, Summariser(), VerificationTracker(tmp_path, None), Reporter(cfg))
    compacted = compactor.compact(history, task="task", turn=1, schemas=[])
    status = compacted[1]["content"].split("\n")[0]
    # The status line stays one line and marks the cut; the whole NEXT line sits in the summary.
    assert status.startswith(STATUS_MARKER) and status.endswith("…")
    assert "NEXT: do the thing" in compacted[1]["content"]


# --- llm: the shapes ---------------------------------------------------------------------

def test_usage_reads_the_providers_nested_details_and_tolerates_their_absence():
    assert Usage.from_response(None, None) == Usage()
    usage = Usage.from_response({"prompt_tokens": 10, "completion_tokens": 7,
                                 "prompt_tokens_details": {"cached_tokens": 4},
                                 "completion_tokens_details": {"reasoning_tokens": 5}}, "length")
    assert usage == Usage(prompt_tokens=10, completion_tokens=7, cached_tokens=4, reasoning_tokens=5,
                          finish_reason="length")


def test_assistant_message_carries_tool_calls_only_when_it_makes_any():
    assert assistant_message("hi") == {"role": "assistant", "content": "hi"}
    assert assistant_message(None) == {"role": "assistant", "content": None}
    call = [{"id": "1", "type": "function", "function": {"name": "bash", "arguments": "{}"}}]
    assert assistant_message(None, call)["tool_calls"] is call
    assert tool_message("1", "out") == {"role": "tool", "tool_call_id": "1", "content": "out"}


# --- config -------------------------------------------------------------------------------

def test_validate_names_what_is_missing_without_exiting(tmp_path):
    cfg = Config(base_url="", api_key="", model="", workdir=tmp_path, trace_dir=tmp_path / "traces")
    with pytest.raises(ConfigError, match=r"Missing required config: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL"
                                           r"\nFill them in: .*\.env$"):
        cfg.validate()


def test_validate_rejects_unknown_modes_and_a_missing_workdir(tmp_path):
    cfg = Config(base_url="http://x", api_key="k", model="m", workdir=tmp_path, trace_dir=tmp_path, tools="both")
    with pytest.raises(ConfigError, match=r"Invalid tools mode: 'both' \(expected static\|dynamic\)"):
        cfg.validate()
    cfg.tools = "static"
    cfg.workdir = tmp_path / "nowhere"
    with pytest.raises(ConfigError, match="Workdir does not exist"):
        cfg.validate()


# --- tools: the sandbox and skills -------------------------------------------------------

def test_workspace_refuses_paths_that_leave_the_root(tmp_path):
    ws = Workspace(tmp_path, 1)
    (tmp_path / "sub").mkdir()
    assert ws.resolve("sub/../x.txt") == tmp_path / "x.txt"
    assert ws.relative(tmp_path / "sub" / "a.py") == "sub/a.py"
    with pytest.raises(ValueError, match="path escapes workspace"):
        ws.resolve("../outside.txt")


def test_shell_commands_do_not_inherit_the_harness_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-not-for-the-model")
    monkeypatch.setenv("LLM_MODEL", "m")
    code = ("import os; print(sorted(k for k in os.environ if k.startswith('LLM_')), "
            "bool(os.environ['PATH']))")
    out, exit_code = Workspace(tmp_path, 20).run(f'{sys.executable!r} -c "{code}"')
    # The key is in the harness's environment, not in the command's; PATH still is.
    assert os.environ["LLM_API_KEY"] == "sk-not-for-the-model"
    assert exit_code == 0 and out == "Exit code: 0\n[] True\n"


def test_parse_skill_reads_front_matter_and_falls_back_to_the_folder_name(tmp_path):
    skill = tmp_path / "demo" / "SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\nname: Demo Skill\ndescription: Shows how.\n---\n\nBODY\n", encoding="utf-8")
    assert parse_skill(skill) == ("Demo Skill", "Shows how.", "BODY")
    plain = tmp_path / "plain" / "SKILL.md"
    plain.parent.mkdir()
    plain.write_text("Just text.\n", encoding="utf-8")
    assert parse_skill(plain) == ("plain", "", "Just text.")


# --- verification -------------------------------------------------------------------------

def test_tree_hash_follows_the_files_and_ignores_caches(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    tracker = VerificationTracker(tmp_path, None)
    before = tracker.tree_hash()
    (tmp_path / "a.py").write_text("x = 2\n")
    after = tracker.tree_hash()
    assert after != before
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "a.cpython-313.pyc").write_bytes(b"\0")
    assert tracker.tree_hash() == after


@pytest.mark.parametrize(("output", "expected"), [
    ("=== 1 failed, 30 passed, 2 warnings in 0.03s ===", (30, 1, 0)),
    ("collected 5 items\n...\n5 passed in 0.1s", (5, 0, 0)),
    ("2 errors in 0.02s", (0, 0, 2)),
    ("1 failed, 1 error in 0.2s", (0, 1, 1)),
    ("Exit code: 1\n3 passed, 1 failed in 0.2s", (3, 1, 0)),      # counts may follow other output
    ("1 passed in 0.1s\nlater: 3 passed, 1 failed in 0.2s", (3, 1, 0)),   # the last summary counts
    ("no summary here", None),
])
def test_parse_pytest_summary(output, expected):
    assert parse_pytest_summary(output) == expected
