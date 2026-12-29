"""The submit check: what is sent back, what is let through, and what happens in the end."""
import asyncio

import pytest

from vakra_agent.arguments import check_arguments
from vakra_agent.loop import REFUSAL, Agent, Call, Reply, Settings, Tool
from vakra_agent.submit import check_answer, unsupported_numbers

TOOL = Tool("get_loans", "", {"type": "object", "properties": {"year": {"type": "integer"}}, "required": ["year"]})


def kind(answer, results=("412",), given=("How many loans in 2024?",)):
    failed = check_answer(answer, list(results), list(given), REFUSAL)
    return failed and failed[0]


@pytest.mark.parametrize("answer, results, expected", [
    ("412", ["412"], None),
    ("412 loans in 2024", ["412"], None),                     # 2024 stands in the question
    ("1,234.5", ["[1234.5]"], None),
    ("3.14", ['{"value": 3.14159}'], None),                   # a rounded copy
    ("Mira Olen", ["Mira Olen"], None),
    (REFUSAL, [], None),                                      # an honest refusal is always allowed
    ("413", ["412"], "unknown number"),
    ("", ["412"], "empty"),
    ("412", [], "no evidence"),
    ("412", ["Error: broken"], "only errors"),
    ('{"name": "get_loans", "arguments": {}}', ["412"], "tool call as text"),
])
def test_rules(answer, results, expected):
    assert kind(answer, results) == expected


def test_digits_inside_names_are_not_numbers():
    assert unsupported_numbers("gene H3K9 and P53", []) == []


class Script:
    """Says the given replies one after the other, then repeats the last one."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def chat(self, messages, tools):
        self.seen.append(messages[-1]["content"])
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def play(model, **settings):
    return asyncio.run(Agent(model, [TOOL], lambda name, a: "412", Settings(**settings)).run("How many loans in 2024?"))


def test_a_wrong_number_goes_back_with_the_reason_and_can_be_corrected():
    model = Script(Reply(calls=[Call("get_loans", {"year": 2024})]), Reply("413"), Reply("412"))
    result = play(model)
    assert result.answer == "412" and result.events == ["sent back: unknown number"]
    assert "not accepted" in model.seen[-1] and "413" in model.seen[-1]


def test_an_answer_from_memory_leads_to_a_real_call():
    result = play(Script(Reply("Maybe 400"), Reply(calls=[Call("get_loans", {"year": 2024})]), Reply("412")))
    assert result.answer == "412" and len(result.calls) == 1


def test_the_check_stops_after_two_tries():
    stubborn = play(Script(Reply(calls=[Call("get_loans", {"year": 2024})]), Reply("413")))
    assert stubborn.answer == "413" and stubborn.events[-1].startswith("kept")      # may be a correct sum, so it stays
    memory = play(Script(Reply("Maybe 400")))
    assert memory.answer == REFUSAL and memory.events.count("sent back: no evidence") == 2


def test_giving_up_without_a_call_is_questioned_once():
    tries = play(Script(Reply(REFUSAL), Reply(calls=[Call("get_loans", {"year": 2024})]), Reply("412")))
    assert tries.answer == "412" and tries.events == ["sent back: gave up"]
    stays = play(Script(Reply(REFUSAL)))
    assert stays.answer == REFUSAL and stays.events == ["sent back: gave up"]


def test_a_tool_name_is_not_a_value():
    schema = {"type": "object", "properties": {"author": {"type": "string"}}}
    assert "Call that tool first" in check_arguments(schema, {"author": "get_author"}, {"get_author"})[1][0]
    assert check_arguments(schema, {"author": "Mira Olen"}, {"get_author"})[1] == []


def test_the_check_can_be_switched_off():
    result = play(Script(Reply("Maybe 400")), submit_tries=0, refuse_without_evidence=False)
    assert result.answer == "Maybe 400" and result.events == []
