"""The agent: rule check, tool shortlist, then a short think-call-read loop."""
import json
from dataclasses import dataclass, field, replace

from .arguments import check_arguments
from .policy import filter_tools, parse_policy
from .shortlist import shortlist
from .submit import check_answer

REFUSAL = "I can not answer."  # the wording of the public training answers
SYSTEM = """You answer questions with tools.
- Take every fact in the answer from a tool result. Do not use your own knowledge.
- One tool call at a time. Use the result of one call as input of the next one if needed.
- Copy names and values exactly as the tools return them.
- When you have the answer, reply with the answer only, short, without tool names.
- If the tools you have cannot give the answer, reply exactly: I can not answer."""


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict


@dataclass(frozen=True)
class Call:
    name: str
    arguments: dict
    id: str = ""


@dataclass
class Reply:
    """What a model returns: text, or tool calls."""
    text: str = ""
    calls: list = field(default_factory=list)


@dataclass
class Settings:
    """Each part can be switched off, so its effect can be measured alone."""
    enforce_policy: bool = True
    shortlist_size: int = 80      # 0 shows every tool. 20 hides a needed tool too often: results/shortlist_recall.json
    check_arguments: bool = True
    refuse_without_evidence: bool = True
    max_calls: int = 15           # training answers need up to 12; the official judge reads at most the last 20 results
    submit_tries: int = 2         # how often an answer that fails the submit check goes back to the model; 0 = no check


@dataclass
class Result:
    answer: str
    calls: list                   # [(Call, result text)], only calls that were really sent
    events: list                  # what each safety part did, for the error analysis
    tools_shown: list


class Agent:
    """`model.chat(messages, tools) -> Reply`; `call_tool(name, arguments) -> str` (may be async)."""

    def __init__(self, model, tools, call_tool, settings=None):
        self.model, self.tools, self.call_tool = model, list(tools), call_tool
        self.settings = settings or Settings()

    def _tools_for(self, question, rule, events):
        policy, tools = parse_policy(rule), self.tools
        if self.settings.enforce_policy and policy.kind not in ("free", "unknown"):
            on_topic = policy.needs_topic_check and self._on_topic(question, policy.topic)
            tools = filter_tools(tools, policy, on_topic)
            events.append(f"policy: {policy.kind}{' (on topic)' if on_topic else ''}, {len(tools)} of {len(self.tools)} tools allowed")
        if self.settings.shortlist_size:
            tools = shortlist(question, tools, self.settings.shortlist_size)
        return tools

    def _on_topic(self, question, topic):
        ask = f"Topic: {topic}\nQuestion: {question}\nIs the question about this topic? Reply with yes or no."
        return self.model.chat([{"role": "user", "content": ask}], []).text.strip().lower().startswith("yes")

    async def run(self, question, history=(), rule="", context=""):
        """`history`: earlier turns as {"role", "content"}; `context`: extra facts such as a data handle."""
        cfg, events, sent = self.settings, [], []
        tools = self._tools_for(question, rule, events)
        by_name = {t.name: t for t in tools}
        system = "\n\n".join(x for x in (SYSTEM, context, f"Rule for tools: {rule}" if rule and rule.strip() else "") if x)
        messages = [{"role": "system", "content": system}, *history, {"role": "user", "content": question}]
        seen, answer, sent_back, failed = set(), "", 0, None
        for _ in range(2 * cfg.max_calls):
            reply = self.model.chat(messages, tools if len(sent) < cfg.max_calls else [])
            if not reply.calls or len(sent) >= cfg.max_calls:
                answer = reply.text.strip()
                can_try = bool(tools) and not sent and "sent back: gave up" not in events
                failed = check_answer(answer, [r for _, r in sent], [question, *(m["content"] for m in history)], REFUSAL, can_try) \
                    if cfg.submit_tries else None
                if failed is None or sent_back == cfg.submit_tries:
                    break
                sent_back += 1
                events.append(f"sent back: {failed[0]}")
                messages += [{"role": "assistant", "content": answer},
                             {"role": "user", "content": f"Your answer was not accepted. {failed[1]}"}]
                continue
            call = reply.calls[0]
            messages.append({"role": "assistant", "content": reply.text, "calls": [call]})
            result, call = await self._one_call(call, by_name, seen, events)
            if result is None:
                result = await self._send(call)
                sent.append((call, result))
            messages.append({"role": "tool", "content": result, "call_id": call.id, "name": call.name})
        if failed and failed[0] == "unknown number":  # it may be a correct sum or count, so the answer stays
            events.append("kept: number not found in the results")
        elif failed:
            events.append(f"refused: {failed[0]}")
            answer = REFUSAL
        if cfg.refuse_without_evidence and not sent and answer != REFUSAL:
            events.append("refused: no tool result supports an answer")
            answer = REFUSAL
        return Result(answer or REFUSAL, sent, events, [t.name for t in tools])

    async def _one_call(self, call, by_name, seen, events):
        """(message for the model, call). The message is None if the call may be sent."""
        if call.name not in by_name:
            events.append("blocked: tool not available")
            return f"Error: there is no tool '{call.name}'. Choose one of the given tools.", call
        if self.settings.check_arguments:
            fixed, problems = check_arguments(by_name[call.name].parameters, call.arguments, by_name)
            if problems:
                events.append("blocked: wrong arguments")
                return "Error: " + "; ".join(problems), call
            if fixed != call.arguments:
                events.append("repaired: arguments")
                call = replace(call, arguments=fixed)
        key = (call.name, json.dumps(call.arguments, sort_keys=True, default=str))
        if key in seen:
            events.append("blocked: repeated call")
            return "Error: you already made this exact call. Use its result or try something else.", call
        seen.add(key)
        return None, call

    async def _send(self, call):
        try:
            result = self.call_tool(call.name, call.arguments)
            if hasattr(result, "__await__"):
                result = await result
            return result if isinstance(result, str) else json.dumps(result, default=str)
        except Exception as error:  # a broken tool must not end the question
            return f"Error: {type(error).__name__}: {error}"
