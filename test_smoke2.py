"""Offline tests for agent2.py against a mock OpenAI-compatible server.

Covers: dynamic vs static schema exposure, skill loading, the tool set, context
compaction, tool_call/tool-result pairing, token accounting and JSONL traces.
"""
import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
AGENT = ROOT / "agent2.py"
BASE = ROOT / ".smoke2"
SUMMARY_SYSTEM_MARKER = "compacting a coding-agent session"
sys.path.insert(0, str(ROOT))
import agent2  # noqa: E402
from agent2 import Agent, SUMMARY_MARKER, VerificationTracker  # noqa: E402
from loolaharness.compaction import flatten  # noqa: E402
from loolaharness.llm import Reply, Usage  # noqa: E402

CURRENT = {}
FULL_SUITE = f"{shlex.quote(sys.executable)} -m pytest -q"


def tc(call_id, name, arguments):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def tc_many(calls):
    """One assistant message with several parallel tool calls."""
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": call_id, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(arguments)}}
                           for call_id, name, arguments in calls]}


def final(text):
    return {"role": "assistant", "content": text}


class MockState:
    def __init__(self, script, usage_fn, summary_script=None):
        self.script = list(script)
        self.usage_fn = usage_fn
        # Per-call summarizer replies: list of (content, finish_reason). Falls back
        # to a normal complete summary once exhausted.
        self.summary_script = list(summary_script or [])
        self.seen = []
        self.reject_thinking = False   # answer 400 "unrecognized argument" to any request carrying `thinking`


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        state = CURRENT["state"]
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        state.seen.append(body)
        if state.reject_thinking and "thinking" in body:
            data = json.dumps({"error": {"message": "Unrecognized request argument supplied: thinking",
                                         "type": "invalid_request_error", "param": "thinking"}}).encode()
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        index = len(state.seen)
        messages = body.get("messages") or []
        summarizing = any(
            m.get("role") == "system" and SUMMARY_SYSTEM_MARKER in str(m.get("content") or "")
            for m in messages
        )
        if summarizing:
            if state.summary_script:
                content, finish = state.summary_script.pop(0)
                message = {"role": "assistant", "content": content, "_finish": finish}
            else:
                message = {"role": "assistant",
                           "content": "SUMMARY: earlier steps completed; the workspace state is known."}
        elif state.script:
            message = dict(state.script.pop(0))
        else:
            message = final("done")
        finish_reason = message.pop("_finish", None) or (
            "tool_calls" if message.get("tool_calls") else "stop")
        payload = {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "model": body.get("model", "test-model"),
            "choices": [{"index": 0, "message": message,
                         "finish_reason": finish_reason}],
            "usage": {"prompt_tokens": state.usage_fn(index), "completion_tokens": 10},
        }
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def fail(message):
    print(f"FAIL: {message}")
    sys.exit(1)


def check(condition, message):
    if not condition:
        fail(message)


def names(request):
    return [tool["function"]["name"] for tool in request.get("tools") or []]


def check_pairing(messages, label):
    pending = set()
    for message in messages:
        role = message.get("role")
        if role == "assistant":
            check(not pending, f"{label}: tool calls without results before an assistant message")
            pending = {call["id"] for call in message.get("tool_calls") or []}
        elif role == "tool":
            call_id = message.get("tool_call_id")
            check(call_id in pending, f"{label}: tool result {call_id!r} has no matching call")
            pending.remove(call_id)
        else:
            check(not pending, f"{label}: unanswered tool calls before a {role} message")
    check(not pending, f"{label}: unresolved tool calls at the end of the request")


def run_scenario(name, files, script, cli, usage_fn=None, env_extra=None, summary_script=None,
                 reject_thinking=False):
    workdir = BASE / name
    shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True)
    for relative, content in files.items():
        target = workdir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    state = MockState(script, usage_fn or (lambda index: 100), summary_script)
    state.reject_thinking = reject_thinking
    CURRENT["state"] = state
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    env = os.environ.copy()
    env.update({
        "LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
        "LLM_API_KEY": "test-key",
        "LLM_MODEL": "test-model",
        "TRACE_DIR": str(workdir / "traces"),
        "TEST_COMMAND": "",
    })
    env.update(env_extra or {})
    command = [sys.executable, str(AGENT), "do the test task", "--workdir", str(workdir), *cli]
    proc = subprocess.run(command, env=env, capture_output=True, text=True, timeout=120)
    server.shutdown()
    thread.join(timeout=5)
    output = proc.stdout + proc.stderr
    if proc.returncode != 0:
        print(output)
        fail(f"{name}: agent exited {proc.returncode}")
    for request in state.seen:
        check_pairing(request.get("messages") or [], name)
    return proc, state, workdir, output


def read_trace(workdir):
    files = list((workdir / "traces").glob("*.jsonl"))
    check(len(files) == 1, f"expected one trace file, got {files}")
    records = [json.loads(line) for line in files[0].read_text().splitlines()]
    summary = [r for r in records if r.get("event") == "run_summary"]
    check(len(summary) == 1, "trace must contain exactly one run_summary")
    return records, summary[0]


def check_token_accounting(records, summary):
    llm = [r for r in records if r.get("event") == "llm"]
    check(summary["prompt_tokens"] == sum(r["prompt_tokens"] for r in llm),
          "run_summary prompt tokens do not match llm events")
    check(summary["completion_tokens"] == sum(r["completion_tokens"] for r in llm),
          "run_summary completion tokens do not match llm events")
    check(summary["total_tokens"] == summary["prompt_tokens"] + summary["completion_tokens"],
          "total_tokens mismatch")


def scenario_dynamic_tools():
    proc, state, workdir, _ = run_scenario(
        "dynamic",
        {"fixture.txt": "alpha\nbeta\n"},
        [
            tc("c1", "load_tools", {"names": ["read_file", "write_file"]}),
            tc("c2", "read_file", {"path": "fixture.txt"}),
            tc("c3", "write_file", {"path": "out.txt", "content": "written by v2"}),
            final("Done dynamic."),
        ],
        ["--tools", "dynamic", "--compaction", "off"],
    )
    check(len(state.seen) == 4, f"dynamic: expected 4 requests, got {len(state.seen)}")
    check(names(state.seen[0]) == ["bash", "load_tools"],
          f"dynamic: first request exposed {names(state.seen[0])}")
    system = state.seen[0]["messages"][0]["content"]
    check("Tool catalog:" in system and "read_file —" in system,
          "dynamic: catalog missing from the system prompt")
    check("read_file" in names(state.seen[1]) and "write_file" in names(state.seen[1]),
          "dynamic: schemas were not exposed after load_tools")
    check((workdir / "out.txt").read_text() == "written by v2", "dynamic: file not written")
    records, summary = read_trace(workdir)
    check(summary["status"] == "finished", "dynamic: run not finished")
    check(summary["tool_calls"] == 3, f"dynamic: tool_calls={summary['tool_calls']}")
    check(summary["unloaded_tool_calls"] == 0, "dynamic: unexpected unloaded tool call")
    check(summary["turns"] == 4, f"dynamic: turns={summary['turns']}")
    check_token_accounting(records, summary)
    print("PASS: dynamic tool loading")


def scenario_static_tools():
    proc, state, workdir, output = run_scenario(
        "static",
        {},
        [tc("c1", "bash", {"command": "echo static-ok"}), final("Done static.")],
        ["--tools", "static", "--compaction", "off"],
    )
    expected = {"bash", "load_tools", "read_file", "write_file", "edit_file", "grep", "glob", "list_dir"}
    check(set(names(state.seen[0])) == expected,
          f"static: exposed {sorted(names(state.seen[0]))}")
    check("Tool catalog:" not in state.seen[0]["messages"][0]["content"],
          "static: catalog should not be present")
    check("static-ok" in output, "static: bash output missing")
    records, summary = read_trace(workdir)
    check(summary["status"] == "finished", "static: run not finished")
    check_token_accounting(records, summary)
    print("PASS: static tool exposure")


def scenario_tool_set():
    proc, state, workdir, output = run_scenario(
        "toolset",
        {"fixture.txt": "alpha\nbeta\n"},
        [
            tc_many([
                ("c1", "edit_file", {"path": "fixture.txt", "old_string": "beta", "new_string": "gamma"}),
                ("c2", "grep", {"pattern": "gamma", "path": "."}),
            ]),
            tc("c3", "glob", {"pattern": "*.txt"}),
            tc("c4", "list_dir", {"path": "."}),
            tc("c5", "bash", {"command": "echo toolset-done"}),
            final("Done tools."),
        ],
        ["--tools", "static", "--compaction", "off"],
    )
    check((workdir / "fixture.txt").read_text() == "alpha\ngamma\n", "toolset: edit failed")
    check("Edited fixture.txt" in output, "toolset: edit result missing")
    tool_results = [str(m.get("content")) for m in state.seen[1]["messages"] if m.get("role") == "tool"]
    check(any("fixture.txt:2: gamma" in result for result in tool_results),
          f"toolset: parallel grep result missing: {tool_results}")
    check("toolset-done" in output, "toolset: bash result missing")
    records, summary = read_trace(workdir)
    check(summary["status"] == "finished" and summary["tool_calls"] == 5,
          f"toolset: status={summary['status']} tools={summary['tool_calls']}")
    check_token_accounting(records, summary)
    print("PASS: read/write/edit/grep/glob/list_dir/bash tools")


def scenario_compaction():
    proc, state, workdir, output = run_scenario(
        "compaction",
        {"fixture.txt": "alpha\nbeta\n"},
        [
            tc("c1", "read_file", {"path": "fixture.txt"}),
            tc("c2", "bash", {"command": "python3 -c \"print('x' * 4000); print('second-turn')\""}),
            tc("c3", "bash", {"command": "python3 -c \"print('third-turn'); print('y' * 4000)\""}),
            final("Done compacted."),
        ],
        ["--tools", "static", "--compaction", "on",
         "--context-window", "10000", "--max-turns", "10"],
        usage_fn=lambda index: 9000 if index <= 3 else 500,
        env_extra={"COMPACT_AT": "0.5", "KEEP_RECENT_RATIO": "0.05", "COMPACT_MIN_TURNS": "0"},
    )
    summarizer_indexes = [
        i for i, request in enumerate(state.seen)
        if any(m.get("role") == "system" and SUMMARY_SYSTEM_MARKER in str(m.get("content") or "")
               for m in request.get("messages") or [])
    ]
    check(len(summarizer_indexes) == 1, f"compaction: expected one summarizer call, got {summarizer_indexes}")
    after = state.seen[summarizer_indexes[0] + 1]
    task_message = after["messages"][1]["content"]
    check("[Context summary of earlier work]" in task_message,
          "compaction: summary marker missing from the compacted history")
    check("SUMMARY:" in task_message, "compaction: summary content missing")
    # The kept tail must be whole turns only: assistant(tool_calls) followed by its tool results.
    tail = after["messages"][2:]
    check(tail and tail[0]["role"] == "assistant" and tail[0].get("tool_calls"),
          f"compaction: kept tail does not start on a full turn: {[m['role'] for m in tail]}")
    check_pairing(after["messages"], "compaction-after")
    # The summarized prefix (turn 1) must be gone from the live history: its tool output
    # survives only inside the summary text, not as a separate tool message.
    check("fixture.txt" not in json.dumps(after["messages"][2:]),
          "compaction: summarized turn is still present as a live message")
    check(sum(1 for m in after["messages"] if m["role"] == "tool") == 1,
          "compaction: expected exactly one kept tool result (the latest turn)")
    check("second-turn" in json.dumps(after["messages"][2:]),
          "compaction: the latest full turn was not kept verbatim")
    check("second-turn" in output and "Done compacted." in output,
          "compaction: run did not continue after compaction")
    records, summary = read_trace(workdir)
    compactions = [r for r in records if r.get("event") == "compaction"]
    check(compactions and compactions[-1]["strategy"] == "elide+summary",
          f"compaction: no elide+summary event in the trace: {[c['strategy'] for c in compactions]}")
    check(compactions[-1]["est_after"] < compactions[-1]["est_before"],
          "compaction: context estimate did not shrink")
    check("SUMMARY:" in compactions[-1].get("summary", ""),
          "compaction: summary text is not recorded in the trace")
    check(summary["status"] == "finished", "compaction: run not finished")
    check(summary["compaction_calls"] >= 1, f"compaction: calls={summary['compaction_calls']}")
    check_token_accounting(records, summary)
    print("PASS: context compaction with summary")


def scenario_request_budget():
    """An unread turn — even one larger than the whole target — is never summarised away
    while it fits in the window: the model asked for that output and has to see it. The
    trace then reports the target as missed instead of meeting it at the model's expense."""
    # The last turn alone is too large for the target: both parallel bash results must reach the model.
    scripts = [tc_many([("a", "bash", {"command": "cat rules.txt"}),
                        ("b", "bash", {"command": "cat cases.txt"})]), final("Done.")]
    files = {"rules.txt": "RULE=17\n" + "A" * 1880, "cases.txt": "B" * 7970 + "\nCASE=23"}
    _, state, workdir, _ = run_scenario(
        "request_budget", files, scripts, ["--context-window", "6000"],
        usage_fn=lambda _: 900, env_extra={"COMPACT_AT": "0.5"},
        summary_script=[("RULE=17 and CASE=23. Next: implement.", "stop")])
    check(not summarizer_requests(state),
          "budget: nothing is older than the unread turn, so there is nothing to summarise")
    last = state.seen[-1]
    check_pairing(last["messages"], "after oversized turn")
    check([m["role"] for m in last["messages"]] == ["system", "user", "assistant", "tool", "tool"]
          and "RULE=17" in last["messages"][3]["content"] and "CASE=23" in last["messages"][4]["content"],
          "budget: the unread oversized turn was cut down")
    records, _ = read_trace(workdir)
    event, = (r for r in records if r["event"] == "compaction")
    check(event["reason"] == "no_older_turns" and event["strategy"] == "elide-only"
          and event["kept_last_turn"] and not event["target_met"] and event["elided_tool_results"] == 0,
          f"budget: wrong account of an unreachable target: {event}")

    # Only a provider that has already refused the request may cost that turn, and only
    # when it cannot fit in the window at all: then everything goes to the summarizer.
    cfg = agent2.Config(base_url="http://unused", api_key="unused", model="mock", workdir=BASE,
                        trace_dir=BASE / "request_budget_forced", context_window=1500, compact_at=0.5)
    agent = Agent(cfg)
    agent._task_message = "do the test task"
    agent.messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "do the test task"},
                      scripts[0],
                      {"role": "tool", "tool_call_id": "a", "content": "Exit code: 0\n" + files["rules.txt"]},
                      {"role": "tool", "tool_call_id": "b", "content": "Exit code: 0\n" + files["cases.txt"]}]
    reply = Reply("RULE=17 and CASE=23.\nNEXT: implement.", [], Usage(finish_reason="stop"))
    with patch.object(agent.llm, "complete", return_value=reply) as llm:
        with contextlib.redirect_stdout(io.StringIO()):
            agent._compact(force=True)
    source = llm.call_args.args[0][-1]["content"]
    check(all(x in source for x in ("cat rules.txt", "cat cases.txt", "RULE=17", "CASE=23")),
          "budget: summarizer lost part of the oversized multi-tool turn")
    check([m["role"] for m in agent.messages] == ["system", "user"] and all(
        x in agent.messages[1]["content"] for x in ("do the test task", "RULE=17", "CASE=23", "next: implement.")),
        "budget: lost task, summary or NEXT hint")
    check_pairing(agent.messages, "forced compaction")
    shutil.rmtree(BASE / "request_budget_forced", ignore_errors=True)
    print("PASS: an unread oversized turn is kept; only a refused request may cost it")


def scenario_budget_fallbacks():
    cfg = agent2.Config(base_url="http://x", api_key="k", model="m", workdir=BASE,
                        trace_dir=BASE / "budget_fallback", context_window=6000, compact_at=0.5)
    big = "Z" * 12000
    for reason, task, turns in (("fixed_prefix_exceeds_target", "TASK" * 3000, 1),
                                ("summary_exceeds_target", "TASK", 2)):
        agent = Agent(cfg)
        agent._task_message = task
        agent.messages = [{"role": "system", "content": "system"}, {"role": "user", "content": task}]
        for index in range(turns):
            agent.messages += [tc(str(index), "bash", {"command": "cat file"}),
                               {"role": "tool", "tool_call_id": str(index), "content": big}]
        calls = []
        def too_large(prefix, max_tokens):
            calls.append(max_tokens)
            return "summary" * 2000
        agent.compactor.summarize = too_large
        agent._compact()
        event = json.loads(agent.trace_path.read_text().splitlines()[-1])
        check(event["reason"] == reason and event["strategy"] == "elide-only", "budget: wrong fallback")
        # Only turns older than the newest one are worth a summary call.
        check(len(calls) == int(reason == "summary_exceeds_target"), "budget: unnecessary summary call")
        check(agent.messages[1]["content"] == task and len(agent.messages) == 2 + 2 * turns,
              "budget: lost history")
        # Whatever happens to the target, the result the model has not read yet stays intact.
        check(agent.messages[-1]["content"] == big, "budget: the unread result was cut")
        check_pairing(agent.messages, "budget fallback")
        if reason == "fixed_prefix_exceeds_target":
            check(not event["target_met"] and event["est_after"] > 2400, "budget: impossible target reported met")
        else:
            check(agent.messages[3]["content"].startswith("[tool result elided"), "budget: older result not elided")
    print("PASS: impossible target and oversized summary keep the task, history and the unread result")


def scenario_compaction_cooldown():
    """Regression: when the kept turns are themselves near the threshold, compaction
    must not fire on every turn (it used to outspend the task 12x in tokens)."""
    # usage stays above the 5000-token threshold on every call, like a run whose
    # kept turns are big; the model keeps issuing one tool call per turn.
    script = [tc(f"c{i}", "bash", {"command": f"echo turn-{i}"}) for i in range(1, 12)] + [final("done")]
    proc, state, workdir, output = run_scenario(
        "cooldown",
        {},
        script,
        ["--tools", "static", "--compaction", "on",
         "--context-window", "10000", "--max-turns", "20"],
        usage_fn=lambda index: 9000,
        env_extra={"COMPACT_AT": "0.5", "COMPACT_MIN_TURNS": "4", "KEEP_RECENT_RATIO": "0.05"},
    )
    summarizer_calls = [
        request for request in state.seen
        if any(m.get("role") == "system" and SUMMARY_SYSTEM_MARKER in str(m.get("content") or "")
               for m in request.get("messages") or [])
    ]
    records, summary = read_trace(workdir)
    main_calls = summary["turns"]
    check(summary["status"] == "finished", f"cooldown: run not finished ({summary['status']})")
    check(summary["compaction_calls"] >= 2, f"cooldown: expected >=2 compactions, got {summary['compaction_calls']}")
    # At most one compaction per COMPACT_MIN_TURNS main turns (plus the first).
    max_allowed = main_calls // 4 + 1
    check(summary["compaction_calls"] <= max_allowed,
          f"cooldown: {summary['compaction_calls']} compactions in {main_calls} turns (max {max_allowed}); "
          f"strategies={[r['strategy'] for r in records if r.get('event') == 'compaction']}")
    # elide-only compactions make no LLM call; the summarizer can only be called at most once per compaction.
    check(len(summarizer_calls) <= summary["compaction_calls"],
          "cooldown: more summarizer calls than compactions")
    check("cooldown" in output, "cooldown: no cooldown message in console output")
    compactions = [r for r in records if r.get("event") == "compaction"]
    check(all(r["messages_after"] < r["messages_before"] for r in compactions if r["strategy"] == "elide+summary"),
          f"cooldown: elide+summary did not shrink history: {[(r['messages_before'], r['messages_after']) for r in compactions]}")
    # Every compaction must leave the history anchored to whole turns only.
    for r in compactions:
        check(r["est_after"] <= r["est_before"], f"cooldown: est grew in {r}")
    check_token_accounting(records, summary)
    print(f"PASS: compaction cooldown ({summary['compaction_calls']} compactions in {main_calls} turns)")


def scenario_truncation():
    """A reply cut off at max_tokens with no tool call is not a finished answer."""
    cut = {"role": "assistant", "content": "def half_written():", "_finish": "length"}
    proc, state, workdir, output = run_scenario(
        "truncation",
        {},
        [cut, tc("c1", "bash", {"command": "echo recovered"}), final("Done after recovery.")],        ["--tools", "static", "--compaction", "off"],
    )
    check(len(state.seen) == 3, f"truncation: expected 3 requests, got {len(state.seen)}")
    followup = state.seen[1]["messages"]
    check(followup[-1]["role"] == "user" and "cut off" in followup[-1]["content"],
          "truncation: no continuation nudge was sent")
    check(followup[-2]["role"] == "assistant" and followup[-2]["content"] == "def half_written():",
          "truncation: the partial reply was not kept in history")
    check("recovered" in output and "Done after recovery." in output, "truncation: run did not recover")
    check("Agent finished" in output and "✂️" in output, "truncation: no truncation message")
    records, summary = read_trace(workdir)
    check(summary["status"] == "finished" and summary["truncated_replies"] == 1,
          f"truncation: status={summary['status']} truncated={summary['truncated_replies']}")
    check(any(r.get("event") == "truncation" for r in records), "truncation: no trace event")
    check_token_accounting(records, summary)

    # Give-up path: after MAX_TRUNCATION_PROMPTS nudges the agent must stop, not loop.
    proc, state, workdir, output = run_scenario(
        "truncation_giveup",
        {},
        [dict(cut), dict(cut), dict(cut), dict(cut), dict(cut), final("never reached")],
        ["--tools", "static", "--compaction", "off"],
        env_extra={"MAX_TRUNCATION_PROMPTS": "2"},
    )
    records, summary = read_trace(workdir)
    check(summary["truncated_replies"] == 2, f"giveup: nudges={summary['truncated_replies']}")
    # 1 initial + 1 request per nudge = 3; the third truncated reply is accepted as final.
    check(len(state.seen) == 3, f"giveup: expected 3 requests (1 + 2 nudges), got {len(state.seen)}")
    check(summary["status"] == "finished", "giveup: agent did not terminate cleanly")
    print("PASS: truncation recovery and give-up")


SUMMARY_RETRY_MARKER = "summary was cut off"


def _compaction_run(name, summary_script, files=None):
    """Drive one compaction with a scripted summarizer; return (state, workdir, output, records, summary)."""
    big1 = "python3 -c \"print('x' * 4000); print('FACT_ALPHA=17')\""
    big2 = "python3 -c \"print('FACT_BETA=23'); print('y' * 4000)\""
    script = [
        tc("c1", "bash", {"command": big1}),
        tc("c2", "bash", {"command": big2}),
        tc("c3", "bash", {"command": "echo third-turn"}),
        final("Done."),
    ]
    proc, state, workdir, output = run_scenario(
        name, files or {}, script,
        ["--tools", "static", "--compaction", "on", "--context-window", "10000", "--max-turns", "10"],
        usage_fn=lambda index: 9000 if index <= 3 else 500,
        env_extra={"COMPACT_AT": "0.5", "KEEP_RECENT_RATIO": "0.05", "COMPACT_MIN_TURNS": "0"},
        summary_script=summary_script,
    )
    records, summary = read_trace(workdir)
    return state, workdir, output, records, summary


def summarizer_requests(state):
    return [r for r in state.seen if any(
        m.get("role") == "system" and SUMMARY_SYSTEM_MARKER in str(m.get("content") or "")
        for m in r.get("messages") or [])]


def scenario_summary_retry_succeeds():
    """finish=length on attempt 1 -> retry with terse prompt -> summary accepted."""
    state, workdir, output, records, summary = _compaction_run(
        "retry_ok",
        [("## 1. Critical facts\n\n- FACT_ALPHA=17\n- FACT_BETA=23\n- pyproject.toml — config", "length"),
         ("TERSE: FACT_ALPHA=17; FACT_BETA=23; next: write tests", "stop")],
    )
    summ = summarizer_requests(state)
    check(len(summ) == 2, f"retry_ok: expected 2 summarizer requests, got {len(summ)}")
    check(SUMMARY_RETRY_MARKER not in summ[0]["messages"][0]["content"],
          "retry_ok: first attempt must use the main prompt")
    check(SUMMARY_RETRY_MARKER in summ[1]["messages"][0]["content"],
          "retry_ok: second attempt must use the terse retry prompt")
    user = state.seen[-1]["messages"][1]["content"]
    check("TERSE: FACT_ALPHA=17" in user, "retry_ok: retry summary not in the live task message")
    check(summary["summary_length_retries"] == 1 and summary["summarizer_calls"] == 2
          and summary["summary_fallbacks"] == 0,
          f"retry_ok: calls={summary['summarizer_calls']} retries={summary['summary_length_retries']} fallbacks={summary['summary_fallbacks']}")
    check(summary["status"] == "finished", "retry_ok: run not finished")
    check_token_accounting(records, summary)
    print("PASS: summary retry succeeds")


def scenario_summary_fallback_on_double_length():
    """Both attempts cut off -> no summary, history kept with tool results elided."""
    state, workdir, output, records, summary = _compaction_run(
        "retry_fail",
        [("## 1. Critical facts\n- partial...", "length"), ("TERSE but also cut...", "length")],
    )
    summ = summarizer_requests(state)
    check(len(summ) == 2, f"retry_fail: expected exactly 2 attempts, got {len(summ)}")
    check(summary["summary_length_retries"] == 1 and summary["summarizer_calls"] == 2
          and summary["summary_fallbacks"] == 1,
          f"retry_fail: calls={summary['summarizer_calls']} retries={summary['summary_length_retries']} fallbacks={summary['summary_fallbacks']}")
    comps = [r for r in records if r.get("event") == "compaction"]
    check(comps and comps[-1]["strategy"] == "elide-only", "retry_fail: expected elide-only fallback")
    # History preserved: the summarized turn is still there as a real message (elided, not dropped).
    last = state.seen[-1]["messages"]
    check(sum(1 for m in last if m["role"] == "tool") == 3,
          f"retry_fail: history was dropped ({[m['role'] for m in last]})")
    check(any("[tool result elided" in str(m.get("content")) for m in last if m["role"] == "tool"),
          "retry_fail: tool results were not elided")
    check("SUMMARY_MARKER" not in output and "falling back to elide" in output,
          "retry_fail: no fallback message in console")
    check(summary["status"] == "finished", "retry_fail: run not finished")
    check_token_accounting(records, summary)
    print("PASS: summary fallback on double length")


def scenario_summary_empty_no_retry():
    """finish=stop with empty content is NOT length: no retry, straight to fallback."""
    state, workdir, output, records, summary = _compaction_run(
        "retry_empty",
        [("", "stop")],
    )
    summ = summarizer_requests(state)
    check(len(summ) == 1, f"retry_empty: empty reply must not trigger a retry, got {len(summ)} requests")
    check(summary["summarizer_calls"] == 1 and summary["summary_length_retries"] == 0
          and summary["summary_fallbacks"] == 1,
          f"retry_empty: calls={summary['summarizer_calls']} retries={summary['summary_length_retries']} fallbacks={summary['summary_fallbacks']}")
    comps = [r for r in records if r.get("event") == "compaction"]
    check(comps and comps[-1]["strategy"] == "elide-only", "retry_empty: expected elide-only fallback")
    check_token_accounting(records, summary)
    print("PASS: empty summary -> fallback without retry")


def scenario_summary_rejects_tool_call():
    # Turn 12 of the published inventory trace returned this text with finish_reason=stop.
    dsml = '<｜｜DSML｜｜ calls>\n<｜｜DSML｜｜ invoke name="bash">\n<｜｜DSML｜｜ parameter name="command" string="true">cat skills/project-rules/SKILL.md; echo ---; for f in tests/*.py; do echo "== $f"; cat "$f"; done</｜｜DSML｜｜ parameter>\n</｜｜DSML｜｜ invoke>\n</｜｜DSML｜｜ calls>'
    fact = "On equal scores, keep the first entry."
    cfg = agent2.Config(base_url="http://unused", api_key="unused", model="mock", workdir=BASE,
                        trace_dir=BASE / "summary_guard", context_window=6000, compact_at=0.5)
    agent = Agent(cfg)
    agent._task_message = "Implement ranking."
    agent.messages = [{"role": "system", "content": "system"},
                      {"role": "user", "content": agent._task_message},
                      {"role": "user", "content": fact}]

    def append_turn(i):
        agent.messages.extend([tc(str(i), "bash", {"command": "ls"}),
                               {"role": "tool", "tool_call_id": str(i), "content": "x" * 10000}])

    append_turn(1)
    valid = Reply("Progress: " + fact, [], Usage(finish_reason="stop"))
    with patch.object(agent.llm, "complete", return_value=valid) as llm:
        agent._compact()
        check(fact in llm.call_args.args[0][-1]["content"], "guard: earlier user constraint was not summarized")
    previous = agent.messages[1]["content"]
    check(SUMMARY_MARKER in previous and fact in previous, "guard: first summary lost the user constraint")
    check(not any(m["content"] == fact for m in agent.messages), "guard: raw clarification should be compacted")

    call = tc("invalid", "bash", {"command": "ls"})["tool_calls"]
    for i, reply in enumerate([Reply(dsml, [], Usage(finish_reason="stop")),
                               Reply("Some progress", call, Usage(finish_reason="stop")),
                               Reply("Some progress", [], Usage(finish_reason="tool_calls"))], 2):
        append_turn(f"{i}a")   # an older turn: the only thing a compaction may summarise
        append_turn(i)
        with patch.object(agent.llm, "complete", return_value=reply) as llm:
            agent._compact()
            check(llm.call_count == 2, "guard: a tool invocation must be retried once with the other prompt")
        check(agent.messages[1]["content"] == previous, "guard: call replaced the last usable summary")
        check_pairing(agent.messages, "guard fallback")
        check(agent.messages[-1]["tool_call_id"] == str(i) and agent.messages[-1]["content"] == "x" * 10000,
              "guard: lost the latest tool result")
    check(agent.metrics.summary_fallbacks == 3 and agent.metrics.summary_tool_call_replies == 6,
          "guard: rejected replies not counted")
    records = [json.loads(line) for line in agent.trace_path.read_text().splitlines()]
    check(sum(r.get("rejection") == "tool_call" for r in records) == 6, "guard: rejection missing from trace")
    print("PASS: tool-call replies are retried once and never replace the previous summary")


def scenario_summary_prompt_adapts():
    """Main prompt cut off -> terse retry fits -> from now on the terse prompt goes first:
    the wasted attempt is paid once per run, not once per compaction."""
    cfg = agent2.Config(base_url="http://x/v1", api_key="k", model="m", workdir=BASE,
                        trace_dir=BASE / "prompt_adapts", tools="static", context_window=4000,
                        compact_at=0.5)
    agent = Agent(cfg)
    agent._task_message = "TASK"
    prompts = []
    replies = [Reply("- partial", [], Usage(prompt_tokens=1, completion_tokens=1, finish_reason="length")),
               Reply("TERSE: facts.", [], Usage(prompt_tokens=1, completion_tokens=1, finish_reason="stop")),
               Reply("TERSE again: facts.", [], Usage(prompt_tokens=1, completion_tokens=1, finish_reason="stop"))]

    def fake_llm(messages, tools, max_tokens, purpose):
        prompts.append(messages[0]["content"])
        return replies[len(prompts) - 1]

    def turn(call_id):
        return [tc(call_id, "bash", {"command": "ls"}),
                {"role": "tool", "tool_call_id": call_id, "content": "y" * 3000}]

    agent.messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "TASK"}]
    agent.messages += turn("c1") + turn("c2")
    with patch.object(agent.llm, "complete", side_effect=fake_llm), contextlib.redirect_stdout(io.StringIO()):
        agent._compact()
        agent.messages += turn("c3")
        agent._compact()
    check(prompts == [agent2.COMPACT_SYSTEM_PROMPT, agent2.COMPACT_RETRY_SYSTEM_PROMPT,
                      agent2.COMPACT_RETRY_SYSTEM_PROMPT],
          "adapts: the prompt that fitted must go first on the next compaction")
    check(agent.metrics.summarizer_calls == 3 and agent.metrics.summary_length_retries == 1
          and agent.metrics.summary_fallbacks == 0, "adapts: wrong call accounting")
    shutil.rmtree(BASE / "prompt_adapts", ignore_errors=True)
    print("PASS: the summariser prompt adapts to the output budget")


def scenario_summary_thinking():
    """By default the summariser is asked exactly like the main loop. SUMMARY_THINKING=off
    adds the provider's switch for hidden reasoning (billed as output) to summary requests
    only; a provider that rejects the argument is asked once more without it, and never
    again with it."""
    script = [tc(f"c{i}", "bash", {"command": f"python3 -c \"print('turn-{i}'); print('x' * 3000)\""})
              for i in range(1, 5)] + [final("done")]
    common = dict(cli=["--tools", "static", "--compaction", "on", "--context-window", "10000",
                       "--max-turns", "10"],
                  usage_fn=lambda index: 9000)
    env = {"COMPACT_AT": "0.5", "KEEP_RECENT_RATIO": "0.05", "COMPACT_MIN_TURNS": "0"}
    off = {**env, "SUMMARY_THINKING": "off"}

    _, state, workdir, _ = run_scenario("thinking_default", {}, script, env_extra=env, **common)
    check(all("thinking" not in r for r in state.seen), "thinking: nothing must be sent by default")
    _, summary = read_trace(workdir)
    check(summary["status"] == "finished", "thinking: run not finished")

    _, state, workdir, _ = run_scenario("thinking_off", {}, script, env_extra=off, **common)
    requests = summarizer_requests(state)
    check(len(requests) >= 2 and all(r.get("thinking") == {"type": "disabled"} for r in requests),
          f"thinking: SUMMARY_THINKING=off must disable reasoning on summary calls, got {[r.get('thinking') for r in requests]}")
    check(all("thinking" not in r for r in state.seen if r.get("tools")),
          "thinking: the main loop must keep the model's default reasoning")

    _, state, workdir, _ = run_scenario("thinking_rejected", {}, script, env_extra=off,
                                        reject_thinking=True, **common)
    requests = summarizer_requests(state)
    check(len(requests) >= 2 and [r.get("thinking") for r in requests]
          == [{"type": "disabled"}] + [None] * (len(requests) - 1),
          f"thinking: expected exactly one probe, got {[r.get('thinking') for r in requests]}")
    _, summary = read_trace(workdir)
    check(summary["status"] == "finished" and summary["compaction_calls"] >= 2,
          "thinking: a rejecting provider broke the run")
    print("PASS: summary calls are plain by default; SUMMARY_THINKING=off is opt-in and probes once")


def scenario_summary_chain():
    """Regression: on the 2nd+ compaction the summarizer must see the previous
    summary (facts survive across compactions) and the new summary must REPLACE the
    old one in the task message (history stays bounded)."""
    summary_seen = {"texts": []}

    def fake_summarize(prefix, max_tokens):
        text = flatten(prefix)
        summary_seen["texts"].append(text)
        return f"SUMMARY#{len(summary_seen['texts'])}\nnext: write tests"

    cfg = agent2.Config(base_url="http://x/v1", api_key="k", model="m", workdir=BASE,
                        trace_dir=BASE / "chain_traces", tools="static", context_window=4000,
                        compact_at=0.5, keep_recent_ratio=0.02, compact_min_turns=0)
    agent = Agent(cfg)
    agent._task_message = "TASK: implement X"
    agent.compactor.summarize = fake_summarize

    def turn(call_id, content):
        return [{"role": "assistant", "content": None,
                 "tool_calls": [{"id": call_id, "type": "function",
                                 "function": {"name": "bash", "arguments": "{}"}}]},
                {"role": "tool", "tool_call_id": call_id, "content": content}]

    agent.messages = [{"role": "system", "content": "s"}, {"role": "user", "content": "TASK: implement X"}]
    agent.messages += turn("c1", "FACT_A " + "a" * 1500) + turn("c2", "FACT_B " + "b" * 1500)
    agent.metrics.turns = 3
    with contextlib.redirect_stdout(io.StringIO()):
        agent._compact()
    check(len(summary_seen["texts"]) == 1, "chain: first compaction did not summarize")
    check("FACT_A" in summary_seen["texts"][0], "chain: first summary was not shown FACT_A")
    first_user = agent.messages[1]["content"]
    check("SUMMARY#1" in first_user and "TASK: implement X" in first_user,
          "chain: task message not preserved / summary missing after 1st compaction")
    check(first_user.startswith(agent2.STATUS_MARKER) and "tests: not run yet" in first_user,
          f"chain: mechanical status line must sit on top of the task message: {first_user[:80]!r}")
    check(first_user.index(agent2.STATUS_MARKER) < first_user.index("TASK: implement X") < first_user.index("SUMMARY#1"),
          "chain: expected order status < task < summary")

    agent.messages += turn("c3", "DECISION_C " + "c" * 1500) + turn("c4", "FACT_D " + "d" * 1500)
    agent.metrics.turns = 6
    with contextlib.redirect_stdout(io.StringIO()):
        agent._compact()
    check(len(summary_seen["texts"]) == 2, "chain: second compaction did not summarize")
    second_input = summary_seen["texts"][1]
    check("SUMMARY#1" in second_input, "chain: 2nd summarizer was NOT shown the previous summary")
    check("DECISION_C" in second_input, "chain: 2nd summarizer was not shown new work")
    user = agent.messages[1]["content"]
    check("SUMMARY#1" not in user and "SUMMARY#2" in user,
          "chain: new summary was appended instead of replacing the old one")
    check(user.count(SUMMARY_MARKER) == 1, "chain: more than one summary marker in the task message")
    check("TASK: implement X" in user, "chain: original task text was lost")
    check(user.startswith(agent2.STATUS_MARKER), "chain: status line missing after 2nd compaction")
    check([m["role"] for m in agent.messages[:2]] == ["system", "user"], "chain: bad roles")
    shutil.rmtree(BASE / "chain_traces", ignore_errors=True)
    print("PASS: summary chains across compactions")


def scenario_test_command_matching():
    """A model rarely spells the configured command byte for byte (`cd … && python -m
    pytest -q 2>&1 | tail -5` was every test run in the published inventory trace)."""
    tracker = VerificationTracker(BASE, FULL_SUITE)
    recognised = [FULL_SUITE, f"{sys.executable} -m pytest -q", "python -m pytest -q", "python3 -m pytest -q",
                  f"cd {shlex.quote(str(BASE))} && python -m pytest -q",
                  "cd . && python -m pytest -q 2>&1 | tail -5",
                  "python -m pytest -q 2>/dev/null | head -n 20"]
    rejected = ["python -m pytest -q tests/test_calc.py", "python -m pytest -q -k add", "pytest -q",
                "echo python -m pytest -q", "cd / && python -m pytest -q",
                "python -m pytest -q && echo done", "python -m pytest -q; pytest -q",
                "python -m pytest -q | grep passed", "python -m coverage run -m pytest -q"]
    with patch.dict(os.environ, {"PATH": str(Path(sys.executable).parent)}):
        for command in recognised:
            check(tracker.is_test_command("bash", {"command": command}),
                  f"test command not recognised: {command}")
        for command in rejected:
            check(not tracker.is_test_command("bash", {"command": command}),
                  f"must not count as the full suite: {command}")
    check(not tracker.is_test_command("bash", {"command": FULL_SUITE, "cwd": "."})
          and not tracker.is_test_command("read_file", {"path": FULL_SUITE}),
          "only a bash command can be the test command")
    print("PASS: the test command is recognised however the model spells it")


# A minimal real project for verification tests: one test, one source file.
MINI_PROJECT = {
    "pyproject.toml": "[project]\nname = 'mini'\n[tool.pytest.ini_options]\ntestpaths = ['tests']\n",
    "calc.py": "def add(a, b):\n    return a + b\n",
    "tests/test_calc.py": "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n",
}


def scenario_verification_stale_edit():
    """Green -> edit breaks it -> model says 'done' -> agent re-runs, red -> model fixes
    -> 'done' -> agent re-runs, green -> finish. Nothing is trusted; the tree hash decides."""
    script = [
        tc("t1", "bash", {"command": FULL_SUITE}),               # green, hash H1
        tc("e1", "write_file", {"path": "calc.py", "content": "def add(a, b):\n    return a - b  # broken\n"}),  # breaks it
        final("Done."),                                                                  # stale finish attempt
        tc("e2", "write_file", {"path": "calc.py", "content": "def add(a, b):\n    return a + b\n"}),  # fixes it
        final("Done."),                                                                  # now verified
    ]
    proc, state, workdir, output = run_scenario(
        "verify_stale", MINI_PROJECT, script,
        ["--tools", "static", "--compaction", "off"], env_extra={"TEST_COMMAND": FULL_SUITE},
    )
    check(len(state.seen) == 5, f"verify_stale: expected 5 scripted LLM calls, got {len(state.seen)}")
    # The agent's own re-run must appear in the conversation handed back to the model.
    after_first_done = state.seen[3]["messages"]
    nudge = after_first_done[-1]["content"]
    check(after_first_done[-1]["role"] == "user" and "test command did not pass" in nudge,
          f"verify_stale: no stale-test nudge handed back: {nudge[:120]!r}")
    check("1 failed" in nudge, "verify_stale: nudge does not contain the red pytest output")
    check("Code changed since the last green test run" in output, "verify_stale: no console message")
    check("Agent finished — verified" in output, "verify_stale: run did not finish in a verified state")
    records, summary = read_trace(workdir)
    check(summary["test_runs"] == 3, f"verify_stale: test_runs={summary['test_runs']} (model 1 + agent 2)")
    check(summary["final_test_reruns"] == 2, f"verify_stale: final_test_reruns={summary['final_test_reruns']}")
    check(summary["stale_finishes_avoided"] == 1, f"verify_stale: stale_finishes_avoided={summary['stale_finishes_avoided']}")
    check(summary["verified_at_finish"] is True, "verify_stale: verified_at_finish should be True")
    runs = [r for r in records if r.get("event") == "final_test_run"]
    check([r["green"] for r in runs] == [False, True], f"verify_stale: final runs went {[(r['green'], r['failed']) for r in runs]}")
    check_token_accounting(records, summary)
    print("PASS: verification catches a stale finish and loops until green")


def scenario_verification_trusted_finish():
    """Green and unchanged -> the agent finishes WITHOUT re-running tests."""
    script = [
        tc("t1", "bash", {"command": FULL_SUITE}),
        final("Done."),
    ]
    proc, state, workdir, output = run_scenario(
        "verify_trusted", MINI_PROJECT, script,
        ["--tools", "static", "--compaction", "off"], env_extra={"TEST_COMMAND": FULL_SUITE},
    )
    check(len(state.seen) == 2, f"verify_trusted: no extra LLM call expected, got {len(state.seen)}")
    check("🔁" not in output, "verify_trusted: tests were re-run although nothing changed")
    check("Agent finished — verified" in output, "verify_trusted: not marked verified")
    records, summary = read_trace(workdir)
    check(summary["final_test_reruns"] == 0 and summary["test_runs"] == 1,
          f"verify_trusted: reruns={summary['final_test_reruns']} runs={summary['test_runs']}")
    print("PASS: verified finish does not re-run tests")


def scenario_verification_limit():
    """A model that keeps saying 'done' without fixing anything is bounded by MAX_FINAL_TEST_RUNS."""
    script = [tc("e0", "write_file", {"path": "calc.py", "content": "def add(a, b):\n    return 9\n"})]
    script += [final("Done.")] * 5
    proc, state, workdir, output = run_scenario(
        "verify_limit", MINI_PROJECT, script,
        ["--tools", "static", "--compaction", "off"],
        env_extra={"MAX_FINAL_TEST_RUNS": "2", "TEST_COMMAND": FULL_SUITE},
    )
    check(len(state.seen) == 4, f"verify_limit: expected 1 + 2 nudges + 1 final = 4 calls, got {len(state.seen)}")
    check("Agent finished — NOT verified" in output, "verify_limit: must finish unverified after the limit")
    records, summary = read_trace(workdir)
    check(summary["final_test_reruns"] == 2 and summary["verified_at_finish"] is False,
          f"verify_limit: reruns={summary['final_test_reruns']} verified={summary['verified_at_finish']}")
    print("PASS: verification loop is bounded")


def scenario_verification_boundaries():
    files = {**MINI_PROJECT, "tests/test_extra.py": "def test_red(): assert False\n"}
    script = [tc("partial", "bash", {"command": FULL_SUITE + " tests/test_calc.py"}), final("Done.")]
    _, _, project, _ = run_scenario("verify_partial", files, script, [],
                                    env_extra={"TEST_COMMAND": FULL_SUITE, "MAX_FINAL_TEST_RUNS": "1"})
    _, summary = read_trace(project)
    check(summary["test_runs"] == summary["final_test_reruns"] == 1 and not summary["verified_at_finish"],
          "a passing subset must not verify a failing full suite")

    _, _, project, _ = run_scenario("verify_disabled", MINI_PROJECT, [final("Done.")], [])
    _, summary = read_trace(project)
    check(summary["test_runs"] == 0 and not summary["verified_at_finish"], "verification must be opt-in")

    files = {**MINI_PROJECT, "tests/test_extra.py":
             "from pathlib import Path\ndef test_edit(): Path('changed.txt').write_text('changed')\n"}
    _, state, project, _ = run_scenario("verify_mutating", files, [final("Done."), final("Done.")], [],
                                        env_extra={"TEST_COMMAND": FULL_SUITE, "MAX_FINAL_TEST_RUNS": "1"})
    _, summary = read_trace(project)
    check(len(state.seen) == 2 and not summary["verified_at_finish"]
          and "changed during" in state.seen[-1]["messages"][-1]["content"],
          "a green run that changed a tracked file must return to the loop")
    tracker = VerificationTracker(project, FULL_SUITE)
    tracker.before_test_run(1)
    check(not tracker.after_test_run("1 passed in 0.02s", 1)["green"], "nonzero exit must override text")
    check(not tracker.after_test_run("", 0)["green"], "pytest without a summary must be unverified")
    print("PASS: verification covers full runs, exit status, tree changes and opt-in")


def scenario_baseline_fixture():
    from benchmarks import run as bench
    state = MockState([tc("where", "bash", {"command": "pwd"}), final("Done.")], lambda _: 10)
    CURRENT["state"] = state
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, LLM_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1",
                            LLM_API_KEY="test-key", LLM_MODEL="test-model"):
                result = bench.run_mode("baseline", bench.MODES["baseline"], "sample", BASE / "bench",
                                        "inspect the fixture", 30, 2)
        finally:
            server.shutdown()
            thread.join()
    check(result["status"] == "finished" and len(state.seen) == 2, "baseline failed to complete")
    check(state.seen[0]["messages"][-1]["content"] == "inspect the fixture", "v2 flags leaked into v1 task")
    pwd = state.seen[1]["messages"][-1]["content"].strip().splitlines()[-1]
    check(Path(pwd).resolve() == (BASE / "bench/baseline/project").resolve(), "bash ran outside its fixture")
    print("PASS: benchmark starts baseline in the fixture copy")


def scenario_skills():
    skill = """---
name: demo
description: Demo skill used by offline tests.
---

DEMO BODY: always answer in haiku.
"""
    proc, state, workdir, output = run_scenario(
        "skills",
        {"skills/demo/SKILL.md": skill},
        [
            tc("c1", "load_tools", {"names": ["skill_demo"]}),
            tc("c2", "skill_demo", {}),
            final("Done skills."),
        ],
        ["--tools", "dynamic", "--compaction", "off"],
    )
    system = state.seen[0]["messages"][0]["content"]
    check("skill_demo" in system, "skills: skill not listed in the catalog")
    check("DEMO BODY" not in system, "skills: skill body leaked into the system prompt")
    check("skill_demo" in names(state.seen[1]), "skills: skill tool not exposed after load_tools")
    tool_messages = [m for m in state.seen[2]["messages"] if m.get("role") == "tool"]
    check(any("DEMO BODY" in str(m.get("content")) for m in tool_messages),
          "skills: skill body was not returned by the tool")
    records, summary = read_trace(workdir)
    check(summary["status"] == "finished", "skills: run not finished")
    check("skill_demo" in json.dumps(records[0]), "skills: skill not recorded in run_start")
    check_token_accounting(records, summary)
    print("PASS: dynamic skill loading")


def scenario_config_guard():
    env = os.environ.copy()
    env.update({"LLM_BASE_URL": "", "LLM_API_KEY": "", "LLM_MODEL": ""})
    proc = subprocess.run(
        [sys.executable, str(AGENT), "hi", "--workdir", str(ROOT)],
        env=env, capture_output=True, text=True, timeout=60,
    )
    output = proc.stdout + proc.stderr
    check(proc.returncode != 0, "config guard: agent started without credentials")
    check("Missing required config" in output and str(ROOT / ".env") in output,
          "config guard: error does not name the missing keys and .env path")
    print("PASS: config guard")


def main():
    if not AGENT.is_file():
        fail(f"missing {AGENT}")
    shutil.rmtree(BASE, ignore_errors=True)
    BASE.mkdir()
    try:
        scenario_dynamic_tools()
        scenario_static_tools()
        scenario_tool_set()
        scenario_compaction()
        scenario_request_budget()
        scenario_budget_fallbacks()
        scenario_compaction_cooldown()
        scenario_truncation()
        scenario_summary_chain()
        scenario_summary_rejects_tool_call()
        scenario_summary_retry_succeeds()
        scenario_summary_fallback_on_double_length()
        scenario_summary_empty_no_retry()
        scenario_summary_prompt_adapts()
        scenario_summary_thinking()
        scenario_test_command_matching()
        scenario_verification_stale_edit()
        scenario_verification_trusted_finish()
        scenario_verification_limit()
        scenario_verification_boundaries()
        scenario_baseline_fixture()
        scenario_skills()
        scenario_config_guard()
    finally:
        shutil.rmtree(BASE, ignore_errors=True)
    print("PASS: all agent2 checks")


if __name__ == "__main__":
    main()
