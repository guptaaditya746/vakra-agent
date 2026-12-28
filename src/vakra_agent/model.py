"""Any OpenAI-compatible chat server (vLLM, Ollama, a hosted API) with the standard library only."""
import json
import os
import time
import urllib.error
import urllib.request

from .loop import Call, Reply


def to_openai(messages, tools):
    out = []
    for m in messages:
        if m.get("calls"):
            out.append({"role": "assistant", "content": m["content"] or None, "tool_calls": [
                {"id": c.id or "call", "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}} for c in m["calls"]]})
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": m.get("call_id") or "call", "content": m["content"]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out, [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.parameters}} for t in tools]


def from_openai(message):
    calls = []
    for c in message.get("tool_calls") or []:
        try:
            arguments = json.loads(c["function"].get("arguments") or "{}")
        except json.JSONDecodeError:
            arguments = {}
        calls.append(Call(c["function"]["name"], arguments if isinstance(arguments, dict) else {}, c.get("id") or ""))
    return Reply(message.get("content") or "", calls)


class ChatModel:
    def __init__(self, model, base_url="http://localhost:8000/v1", key_variable="LLM_API_KEY", timeout=120, retries=3, temperature=0.0):
        self.model, self.url = model, base_url.rstrip("/") + "/chat/completions"
        self.key, self.timeout, self.retries, self.temperature = os.environ.get(key_variable, ""), timeout, retries, temperature

    def chat(self, messages, tools):
        messages, tools = to_openai(messages, tools)
        body = {"model": self.model, "messages": messages, "temperature": self.temperature, **({"tools": tools} if tools else {})}
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {self.key}"} if self.key else {})}
        for attempt in range(self.retries):
            try:
                request = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
                with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                    return from_openai(json.load(answer)["choices"][0]["message"])
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == self.retries - 1:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == self.retries - 1:
                    raise
            time.sleep(2 ** attempt)
