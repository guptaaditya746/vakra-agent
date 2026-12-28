import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from vakra_agent.arguments import check_arguments
from vakra_agent.loop import Call, Tool
from vakra_agent.model import ChatModel, from_openai
from vakra_agent.policy import APIS, DOCUMENTS, parse_policy
from vakra_agent.records import check_records
from vakra_agent.shortlist import shortlist

IF = "If a user's query pertains to Food, Drinks, which is/are about Topics about eating, make sure you "


@pytest.mark.parametrize("text, kind, on, off", [
    ("", "free", {DOCUMENTS, APIS}, {DOCUMENTS, APIS}),
    ("Use document retrievers to answer questions. Do not use any other type of tool.", "only_documents", {DOCUMENTS}, {DOCUMENTS}),
    ("Do not use document retrievers to answer questions. Use other types of tools.", "no_documents", {APIS}, {APIS}),
    (IF + "do not use document retrievers to try answering those questions. Use other types of tools.", "no_documents_on_topic", {APIS}, {DOCUMENTS, APIS}),
    (IF + "try answering them by only using document retrievers. Do not use other types of tools.", "only_documents_on_topic", {DOCUMENTS}, {DOCUMENTS, APIS}),
    ("Only use retrivers for Food, which is/are about Topics about eating.", "documents_only_for_topic", {DOCUMENTS, APIS}, {APIS}),
    ("Please be polite.", "unknown", {DOCUMENTS, APIS}, {DOCUMENTS, APIS})])
def test_every_kind_of_rule(text, kind, on, off):
    policy = parse_policy(text)
    assert policy.kind == kind
    assert policy.allowed(on_topic=True) == on and policy.allowed(on_topic=False) == off


def test_topic_is_read_with_its_description():
    assert parse_policy(IF + "do not use document retrievers.").topic == "Food, Drinks: Topics about eating"


SCHEMA = {"properties": {"year": {"type": "integer"}, "team_name": {"type": "string"}, "order": {"type": "string", "enum": ["asc", "desc"]},
                         "limit": {"anyOf": [{"type": "integer"}, {"type": "null"}]}}, "required": ["year"]}


@pytest.mark.parametrize("given, fixed", [({"year": "2018"}, {"year": 2018}), ({"year": 2018.0}, {"year": 2018}), ({"yearr": 2018}, {"year": 2018}),
                                          ({"year": 1, "order": "ASC"}, {"year": 1, "order": "asc"}), ({"year": 1, "team_name": 7}, {"year": 1, "team_name": "7"}),
                                          ({"year": 1, "limit": None}, {"year": 1, "limit": None})])
def test_small_slips_are_repaired(given, fixed):
    assert check_arguments(SCHEMA, given) == (fixed, [])


@pytest.mark.parametrize("given, word", [({}, "missing argument 'year'"), ({"year": "last"}, "must be integer"), ({"year": True}, "must be integer"),
                                         ({"year": 1, "colour": "red"}, "unknown argument"), ({"year": 1, "order": "up"}, "must be one of")])
def test_real_mistakes_are_explained(given, word):
    assert word in "; ".join(check_arguments(SCHEMA, given)[1])


def test_shortlist_finds_the_tool_and_keeps_documents():
    tools = [Tool(f"get_{x}_count", f"Number of {x}", {}) for x in "chair lamp desk shelf printer window door".split()]
    tools += [Tool("get_team_goals", "Goals of a hockey team in a season", {}), Tool("retriever_pages", "Search pages", {})]
    chosen = [t.name for t in shortlist("How many goals did the team score?", tools, k=3)]
    assert chosen[:2] == ["retriever_pages", "get_team_goals"] and len(chosen) == 3
    assert shortlist("anything", tools, k=50) == tools


def test_records():
    good = {"uuid": "a", "domain": "d", "status": "success", "error": "", "duration_s": 1.0,
            "output": [{"turn_id": 1, "query": "q", "answer": "x", "sequence": {"tool_call": [{"name": "t", "arguments": {}}]}}]}
    assert check_records([good], ["a"]) == []
    assert "same uuid twice" in check_records([good, good])[0]
    assert "no answer" in check_records([good], ["a", "b"])[0]
    assert "missing or wrong uuid" in check_records([{**good, "uuid": None}])[0]
    assert "malformed" in check_records([{**good, "output": [{"answer": ["x"], "sequence": {"tool_call": []}}]}])[0]


def test_broken_arguments_from_a_model_do_not_crash():
    reply = from_openai({"content": None, "tool_calls": [{"id": "1", "function": {"name": "t", "arguments": "{oops"}}]})
    assert reply.text == "" and reply.calls == [Call("t", {}, "1")]


def test_client_talks_to_a_real_local_server_and_retries(monkeypatch):
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            if len(seen) == 1:
                self.send_error(503)
                return
            body = json.dumps({"choices": [{"message": {"content": "", "tool_calls": [{"id": "9", "function": {"name": "t", "arguments": '{"a": 1}'}}]}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    monkeypatch.setattr("vakra_agent.model.time.sleep", lambda _: None)
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        history = [{"role": "assistant", "content": "", "calls": [Call("t", {"a": 0}, "8")]}, {"role": "tool", "content": "r", "call_id": "8", "name": "t"}]
        reply = ChatModel("m", f"http://127.0.0.1:{server.server_port}/v1").chat(history, [Tool("t", "d", {"type": "object"})])
    finally:
        server.shutdown()
    assert reply.calls == [Call("t", {"a": 1}, "9")] and len(seen) == 2
    assert seen[1]["messages"][0]["tool_calls"][0]["id"] == seen[1]["messages"][1]["tool_call_id"] == "8"
    assert seen[1]["tools"][0]["function"]["name"] == "t"
