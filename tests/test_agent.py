import asyncio

from vakra_agent.demo import CASES, NO_DOCS, TOOLS, call_tool, table
from vakra_agent.loop import REFUSAL, Agent, Call, Reply, Settings


class Script:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def chat(self, messages, tools):
        self.asked.append((messages[-1]["content"], [t.name for t in tools]))
        return self.replies.pop(0) if self.replies else Reply("done")


def run(model, question="q", rule="", settings=None, **kw):
    return asyncio.run(Agent(model, TOOLS, call_tool, settings).run(question, rule=rule, **kw))


YEAR = Reply(calls=[Call("get_book_year", {"title": "Night Ferry"})])


def test_demo_table():
    rows = table()
    assert [sum(r.values()) for r in rows.values()] == [2, 4, 5, 7]
    assert len(CASES) == 7


def test_forbidden_tools_are_never_shown_and_never_called():
    model = Script(Reply(calls=[Call("retriever_library_pages", {"query": "rare"})]), Reply("11:00"))
    result = run(model, rule=NO_DOCS)
    assert all("retriever_library_pages" not in names for _, names in model.asked)
    assert result.calls == [] and result.answer == REFUSAL


def test_a_repeated_call_is_not_sent_twice():
    result = run(Script(YEAR, YEAR, Reply("2011")))
    assert len(result.calls) == 1 and "blocked: repeated call" in result.events and result.answer == "2011"


def test_the_agent_always_stops():
    class Endless:
        n = 0

        def chat(self, messages, tools):
            self.n += 1
            return Reply(calls=[Call("get_lamps_count", {"floor": self.n})])

    result = run(Endless(), settings=Settings(max_calls=3))
    assert len(result.calls) == 3 and result.answer == REFUSAL


def test_a_broken_tool_becomes_a_message():
    model = Script(Reply(calls=[Call("get_book_year", {"title": "No Such Book"})]), Reply("unknown"))
    run(model)
    assert model.asked[1][0].startswith("Error: KeyError")


def test_history_and_context_reach_the_model():
    class Look(Script):
        def chat(self, messages, tools):
            self.messages = getattr(self, "messages", None) or list(messages)  # the first request; later ones hold sent-back answers
            return Reply("x")

    model = Look()
    run(model, "and in 2019?", history=[{"role": "user", "content": "first"}, {"role": "assistant", "content": "412"}], context="handle: h1")
    assert [m["role"] for m in model.messages] == ["system", "user", "assistant", "user"] and "handle: h1" in model.messages[0]["content"]
