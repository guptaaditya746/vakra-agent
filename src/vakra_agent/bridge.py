"""Plug our agent into VAKRA's own runner. VAKRA is imported from a separate checkout; none of its code is here."""
import asyncio
import time

from .loop import Agent, Settings, Tool


def _schema(tool):
    schema = getattr(tool, "args_schema", None)
    if isinstance(schema, dict):
        return schema
    return schema.model_json_schema() if schema is not None else {"type": "object", "properties": {}}


def _text(result):
    if isinstance(result, list):  # MCP text blocks
        return "\n".join(str(x.get("text", x)) if isinstance(x, dict) else str(x) for x in result)
    return str(result)


class _Threaded:
    """The runner is async and our model client is not; answers are fetched in the agent's own thread."""

    def __init__(self, tools, loop):
        self.tools, self.loop = tools, loop

    def __call__(self, name, arguments):
        future = asyncio.run_coroutine_threadsafe(self.tools[name].ainvoke(arguments), self.loop)
        return _text(future.result())


HANDLES = """The data is on the server, not in this text. You work with names of tables, called handles.
Start with the handle: {handle}
Pass a handle as the data argument of a tool. Each tool returns a new handle or a value; use the new handle in the next call.
What the first table looks like: {peek}"""


def make_agent_class(runner_agent, response_class, refresh=None, on_result=None):
    """A subclass of the runner's agent, because the runner checks the type and sets two fields on it.

    `refresh`: async function that returns the current tools. Task 1 needs it: its server switches between two sets of
    tools from question to question, and the runner reads the list only once per domain.
    `on_result`: called with (loop.Result or None, seconds) after every question, for the live dashboard.
    """

    class VakraAgent(runner_agent):
        def __init__(self, model, tools, settings=None):
            self._tools = [t for t in tools if t.name != "get_data"]  # get_data is called by the runner, not by the model
            self._shortlister = None
            self._initial_data_handle = self._initial_data_peek = None
            self._model, self._settings = model, settings or Settings()

        async def run(self, input, additional_instructions=None):
            if isinstance(input, str):
                question, history = input, []
            else:
                turns = [{"role": m.role, "content": m.content} for m in input if m.role in ("user", "assistant")]
                last = max(i for i, m in enumerate(turns) if m["role"] == "user")
                question, history = turns[last]["content"], turns[:last]
            handle = self._initial_data_handle
            context = HANDLES.format(handle=handle, peek=self._initial_data_peek) if handle else ""
            if refresh is not None:
                self._tools = [t for t in await refresh() if t.name != "get_data"]
            tools = [Tool(t.name, t.description or "", _schema(t)) for t in self._tools]
            call = _Threaded({t.name: t for t in self._tools}, asyncio.get_running_loop())
            agent = Agent(self._model, tools, call, self._settings)
            result, started = None, time.monotonic()
            try:
                result = await asyncio.to_thread(lambda: asyncio.run(agent.run(question, history, additional_instructions or "", context)))
            finally:  # a crash is counted too, and then handled by the runner as before
                if on_result is not None:
                    on_result(result, time.monotonic() - started)
            return response_class(
                content=result.answer,
                tool_calls=[{"tool_name": c.name, "arguments": c.arguments, "result": r} for c, r in result.calls],
                metadata={"events": result.events}, all_tools=[t.name for t in tools], shortlisted_tools=result.tools_shown)

    return VakraAgent
