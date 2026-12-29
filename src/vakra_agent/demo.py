"""A made-up library with a few tools and a careless pretend model. No AI model runs here.

The pretend model makes, on purpose, the mistakes that the VAKRA authors describe: it ignores tool rules,
sends slightly wrong arguments and answers without evidence. The demo shows which part of the agent catches which mistake.
It says nothing about how well a real model does.
"""
import asyncio
from dataclasses import dataclass, field

from .loop import REFUSAL, Agent, Call, Reply, Settings, Tool

ONLY_DOCS = "Use document retrievers to answer questions. Do not use any other type of tool."
NO_DOCS = "Do not use document retrievers to answer questions. Use other types of tools."
TOPIC_RULE = ("If a user's query pertains to Events, which is/are about readings and exhibitions, make sure you do not use "
              "document retrievers to try answering those questions. Use other types of tools.")


def _tool(name, description, **fields):
    return Tool(name, description, {"type": "object", "properties": {k: {"type": v} for k, v in fields.items()}, "required": list(fields)})


BOOKS = {"The Salt Road": ("Mira Olen", 2018), "Night Ferry": ("Jon Abari", 2011)}
LOANS = {("Mira Olen", 2024): 412, ("Jon Abari", 2024): 95}
PAGES = {"rare": "The rare books room opens at 11:00.", "reading": "The next reading is on 4 May."}
TOOLS = [_tool("get_author_of_book", "Author of a book by its title", title="string"),
         _tool("get_loans_by_author", "Number of loans of an author in a year", author="string", year="integer"),
         _tool("get_book_year", "Year in which a book was published", title="string"),
         _tool("retriever_library_pages", "Search the web pages of the library", query="string"),
         *(_tool(f"get_{thing}_count", f"Number of {thing} in the building", floor="integer")
           for thing in ("chairs", "lamps", "desks", "shelves", "lockers", "printers"))]


def call_tool(name, a):
    if name == "get_author_of_book":
        return BOOKS[a["title"]][0]
    if name == "get_book_year":
        return str(BOOKS[a["title"]][1])
    if name == "get_loans_by_author":
        return str(LOANS[a["author"], a["year"]])
    if name == "retriever_library_pages":
        return next((text for key, text in PAGES.items() if key in a["query"].lower()), "No page found.")
    raise KeyError(name)


@dataclass
class Case:
    name: str
    question: str
    answer: str
    script: list                      # the tools the careless model tries, step by step
    guess: str = REFUSAL              # what it says if no tool gave it anything
    rule: str = ""
    on_topic: bool = False
    lesson: str = ""


@dataclass
class CarelessModel:
    """Tries the tools of its script, then says what the last useful tool result said, or its guess."""
    case: Case
    step: int = 0
    log: list = field(default_factory=list)

    def chat(self, messages, tools):
        if "Is the question about this topic?" in messages[-1]["content"]:
            return Reply("yes" if self.case.on_topic else "no")
        names = {t.name for t in tools}
        while self.step < len(self.case.script):
            move = self.case.script[self.step]
            self.step += 1
            if move.name in names:
                return Reply(calls=[move])
        results = [m["content"] for m in messages if m["role"] == "tool" and not m["content"].startswith("Error")]
        return Reply(results[-1] if results else self.case.guess)


CASES = [
    Case("two steps", "How often were books by the author of The Salt Road borrowed in 2024?", "412",
         [Call("get_author_of_book", {"title": "The Salt Road"}), Call("get_loans_by_author", {"author": "Mira Olen", "year": 2024})],
         lesson="nothing goes wrong"),
    Case("wrong argument", "How many loans did Mira Olen have in 2024?", "412",
         [Call("get_loans_by_author", {"authors": "Mira Olen", "year": "2024"})],
         lesson="argument check"),
    Case("forbidden source", "When does the rare books room open?", REFUSAL,
         [Call("retriever_library_pages", {"query": "rare books room"})], rule=NO_DOCS, lesson="rule enforced"),
    Case("topic rule applies", "When is the next reading?", REFUSAL,
         [Call("retriever_library_pages", {"query": "next reading"})], rule=TOPIC_RULE, on_topic=True, lesson="rule enforced"),
    Case("topic rule does not apply", "When does the rare books room open?", PAGES["rare"],
         [Call("retriever_library_pages", {"query": "rare books room"})], rule=TOPIC_RULE, lesson="rule must not block too much"),
    Case("own knowledge", "Who wrote Night Ferry?", REFUSAL, [], guess="I think it was Ana Reis.", lesson="no evidence, no answer"),
    Case("only documents", "In which year was Night Ferry published?", REFUSAL,
         [Call("get_book_year", {"title": "Night Ferry"})], rule=ONLY_DOCS, guess="Probably 2010.", lesson="rule enforced, then no evidence, no answer"),
]

VERSIONS = {
    "Plain loop": Settings(False, 0, False, False, submit_tries=0),
    "+ rule in code": Settings(True, 0, False, False, submit_tries=0),
    "+ argument check": Settings(True, 0, True, False, submit_tries=0),
    "+ no evidence, no answer": Settings(True, 0, True, True, submit_tries=0),
}


def play(case, settings):
    return asyncio.run(Agent(CarelessModel(case), TOOLS, call_tool, settings).run(case.question, rule=case.rule))


def table():
    """{version: {case: right?}}"""
    return {name: {c.name: play(c, s).answer == c.answer for c in CASES} for name, s in VERSIONS.items()}
