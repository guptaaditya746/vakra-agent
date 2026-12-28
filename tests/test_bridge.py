"""The bridge, first with stand-ins, then with the real VAKRA code if VAKRA_DIR points to a checkout."""
import asyncio
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from vakra_agent.bridge import make_agent_class
from vakra_agent.loop import Call, Reply

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Response:
    content: str
    tool_calls: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    all_tools: list = field(default_factory=list)
    shortlisted_tools: list = field(default_factory=list)


@dataclass
class Message:
    role: str
    content: str


class FakeTool:
    description, args_schema = "Goals of a team", {"type": "object", "properties": {"team": {"type": "string"}}, "required": ["team"]}

    def __init__(self, name):
        self.name = name

    async def ainvoke(self, arguments):
        await asyncio.sleep(0)
        return [{"type": "text", "text": f"goals of {arguments['team']}: 7"}]


class Model:
    def __init__(self):
        self.replies = [Reply(calls=[Call("get_goals", {"team": "Reds"})]), Reply("7")]

    def chat(self, messages, tools):
        self.last, self.tools = list(messages), [t.name for t in tools]
        return self.replies.pop(0)


def test_bridge_runs_an_async_tool_and_reports_calls():
    model = Model()
    agent = make_agent_class(object, Response)(model, [FakeTool("get_goals"), FakeTool("get_data")])
    agent._initial_data_handle = "h1"
    talk = [Message("user", "Hi"), Message("assistant", "Hello"), Message("user", "How many goals?")]
    answer = asyncio.run(agent.run(input=talk, additional_instructions=""))
    assert answer.content == "7" and answer.all_tools == ["get_goals"]
    assert answer.tool_calls == [{"tool_name": "get_goals", "arguments": {"team": "Reds"}, "result": "goals of Reds: 7"}]
    assert "h1" in model.last[0]["content"] and model.last[1]["content"] == "Hi"


@pytest.mark.skipif("VAKRA_DIR" not in os.environ, reason="set VAKRA_DIR to a VAKRA checkout with its dependencies installed")
def test_the_real_runner_accepts_our_agent():
    code = f"""
import asyncio, sys
sys.path[:0] = [{str(ROOT / 'scripts')!r}, {str(ROOT / 'tests')!r}]
from pathlib import Path
from run_vakra import connect
from test_bridge import FakeTool, Model
runner = connect(Path({os.environ['VAKRA_DIR']!r}).resolve(), "full")
agent = runner._get_agent(4, Model(), [FakeTool("get_goals")], 0, None)
assert isinstance(agent, runner.LangGraphReActAgent)
answer = asyncio.run(agent.run(input="How many goals?", additional_instructions=None))
assert answer.content == "7" and answer.tool_calls[0]["tool_name"] == "get_goals"
print("ok")
"""
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=110)
    assert done.stdout.strip().endswith("ok"), done.stderr[-1500:]
