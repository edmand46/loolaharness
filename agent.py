"""Minimal coding agent loop — one tool: bash."""
import json, os, sys, subprocess
from pathlib import Path

import requests
from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_FILE)

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip().rstrip("/")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "120"))
BASH_TIMEOUT = int(os.getenv("BASH_TIMEOUT", "120"))
MAX_TURNS = int(os.getenv("MAX_TURNS", "1000"))
MAX_TOOL_OUTPUT = 20000
LLM_HEADERS = {"Content-Type": "application/json", "Authorization": f"Bearer {LLM_API_KEY}"}

SYSTEM_PROMPT = """\
You are a coding agent. Your job is to help the user with programming tasks.

You have access to ONE tool: `bash` — which executes shell commands and returns stdout/stderr.

Workflow:
1. Plan what needs to be done.
2. Use `bash` to read files, run commands, write code, etc.
3. After gathering enough information or completing the task, give your final answer in natural language.
4. To finish, reply with a regular message (no tool call).

Be concise. Explain what you're doing before each command."""

LLM_TOOLS = [
    {"type": "function",
     "function": {"name": "bash",
                  "description": "Execute a shell command and return the output.",
                  "parameters": {"type": "object",
                                 "properties": {
                                     "command": {"type": "string", "description": "The bash command to execute."}
                                 },
                                 "required": ["command"]}
                 }
            }]


def require_config() -> None:
    values = {"LLM_BASE_URL": LLM_BASE_URL, "LLM_API_KEY": LLM_API_KEY, "LLM_MODEL": LLM_MODEL}
    missing = [name for name, value in values.items() if not value]
    if missing:
        sys.exit(f"Missing required config: {', '.join(missing)}\nFill them in: {ENV_FILE}")


def run_bash(command: str) -> str:
    try:
        command_result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=BASH_TIMEOUT)
        out = command_result.stdout + (f"\nSTDERR:\n{command_result.stderr}" if command_result.stderr else "")
        return f"Exit code: {command_result.returncode}\n{out}"
    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {BASH_TIMEOUT}s"


def call_tool(name: str, arguments: dict) -> str:
    func = {"bash": run_bash}.get(name)
    if not func:
        return f"Error: unknown tool '{name}'"
    try:
        return func(**arguments)
    except Exception as e:
        return f"Error calling {name}: {e}"


def call_llm(messages):
    payload = {"model": LLM_MODEL, "messages": messages, "tools": LLM_TOOLS, "tool_choice": "auto",
               "temperature": 0.1, "max_tokens": 4096}
    try:
        llm_http_response = requests.post(f"{LLM_BASE_URL}/chat/completions", json=payload,
                                          headers=LLM_HEADERS, timeout=LLM_TIMEOUT)
    except requests.RequestException as e:
        raise SystemExit(f"LLM request failed ({LLM_BASE_URL}): {e}") from e
    if llm_http_response.status_code >= 400:
        raise SystemExit(f"LLM HTTP {llm_http_response.status_code}: {llm_http_response.text[:2000]}")
    msg = llm_http_response.json()["choices"][0]["message"]
    content = (msg.get("content") or "").strip()
    tool_calls = msg.get("tool_calls") or []
    return content, tool_calls


def agent_loop(user_message: str) -> None:
    messages: list[dict[str, object]] = [
        {"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_message}
    ]
    for turn in range(1, MAX_TURNS + 1):
        print(f"\n{'='*60}\n🔄 Turn {turn}\n{'='*60}")
        content, tool_calls = call_llm(messages)
        if content:
            print(f"\n🤖 {content}")
        if not tool_calls:
            print("(no text output)" if not content else "")
            print("✅ Agent finished")
            return
        messages.append({"role": "assistant", "content": content or None, "tool_calls": tool_calls})
        prefix = "\n" if content else ""
        for tool_call in tool_calls:
            function = tool_call["function"]["name"]
            arguments_raw = tool_call["function"].get("arguments") or "{}"
            tool_call_id = tool_call["id"]
            print(f"{prefix}🔧 Tool: {function}({arguments_raw})")
            try:
                arguments = json.loads(arguments_raw)
            except json.JSONDecodeError as e:
                result = f"Error: invalid tool arguments JSON: {e}"
            else:
                if not isinstance(arguments, dict):
                    result = f"Error: tool arguments must be a JSON object, got {type(arguments).__name__}"
                else:
                    result = call_tool(function, arguments)
            print(f"   → {result[:500]}{'...' if len(result)>500 else ''}")
            if len(result) > MAX_TOOL_OUTPUT:
                result = result[:MAX_TOOL_OUTPUT] + f"\n... [truncated {len(result) - MAX_TOOL_OUTPUT} chars]"
            messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": result})
    print(f"\n⚠️  Max turns ({MAX_TURNS}) reached. Stopping.")


if __name__ == "__main__":
    prompt = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    if not prompt.strip():
        print("No task provided. Exiting.")
        sys.exit(1)
    require_config()
    agent_loop(prompt)
