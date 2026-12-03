"""Offline smoke test: runs agent.py against a local mock OpenAI-compatible server."""
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AGENT = ROOT / "agent.py"


class MockLLM(BaseHTTPRequestHandler):
    requests_seen = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        MockLLM.requests_seen.append(body)
        first = len(MockLLM.requests_seen) == 1
        if first:
            message = {
                "role": "assistant",
                "content": "Running a tool.",
                "tool_calls": [{
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "bash", "arguments": json.dumps({"command": "echo hello-from-tool"})},
                }],
            }
        else:
            message = {"role": "assistant", "content": "Smoke test passed."}
        payload = {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "model": body.get("model", "test-model"),
            "choices": [{
                "index": 0,
                "message": message,
                "finish_reason": "tool_calls" if first else "stop",
            }],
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


def main():
    MockLLM.requests_seen = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}/v1"

    env = os.environ.copy()
    env.update(LLM_BASE_URL=base_url, LLM_API_KEY="test-key", LLM_MODEL="test-model")

    run = subprocess.run(
        [sys.executable, str(AGENT), "run the smoke test"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=120,
    )
    server.shutdown()
    thread.join(timeout=5)

    output = run.stdout + run.stderr
    print(output)
    print("-" * 60)

    if run.returncode != 0:
        fail(f"agent exited {run.returncode}")
    for marker in ("🔧 Tool: bash", "hello-from-tool", "Smoke test passed.", "Agent finished"):
        if marker not in output:
            fail(f"missing marker: {marker!r}")
    if len(MockLLM.requests_seen) != 2:
        fail(f"expected 2 LLM requests, got {len(MockLLM.requests_seen)}")

    messages = MockLLM.requests_seen[1].get("messages", [])
    roles = [m.get("role") for m in messages]
    if roles != ["system", "user", "assistant", "tool"]:
        fail(f"unexpected conversation roles: {roles}")
    tool_msg = messages[-1]
    if tool_msg.get("tool_call_id") != "call_1":
        fail(f"tool result not linked to call_1: {tool_msg}")
    if "hello-from-tool" not in tool_msg.get("content", ""):
        fail("tool output was not sent back to the model")
    if not MockLLM.requests_seen[1].get("tools"):
        fail("tools schema missing from request")

    # Config guard: no credentials -> clear error naming the .env file.
    missing_env = os.environ.copy()
    missing_env.update(LLM_BASE_URL="", LLM_API_KEY="", LLM_MODEL="")
    missing = subprocess.run(
        [sys.executable, str(AGENT), "hi"], cwd=ROOT, env=missing_env,
        capture_output=True, text=True, timeout=60,
    )
    if missing.returncode == 0 or "Missing required config" not in missing.stdout + missing.stderr:
        fail("missing-config error not reported")
    if str(ROOT / ".env") not in missing.stdout + missing.stderr:
        fail(".env path not reported in the config error")

    # Prove .env file loading using a throwaway copy, so the real .env is never touched.
    tmp = ROOT / ".smoke_tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        shutil.copy(AGENT, tmp / "agent.py")
        (tmp / ".env").write_text(
            "LLM_BASE_URL=http://example.invalid/v1\nLLM_API_KEY=dotenv-key\nLLM_MODEL=from-dotenv\n"
        )
        probe_env = os.environ.copy()
        for key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
            probe_env.pop(key, None)
        probe = subprocess.run(
            [sys.executable, "-c", "import agent; print(agent.LLM_MODEL, agent.LLM_BASE_URL)"],
            cwd=tmp, env=probe_env, capture_output=True, text=True, timeout=60,
        )
        if probe.stdout.strip() != "from-dotenv http://example.invalid/v1":
            fail(f".env not loaded: {probe.stdout.strip()!r} {probe.stderr.strip()!r}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("PASS: agent loop, tool dispatch, config guard, .env loading")


if __name__ == "__main__":
    main()
