"""Turn a written tool rule into something code can enforce.

VAKRA's hardest task adds a sentence such as "do not use document retrievers". A model can forget it.
Code cannot: a forbidden tool is simply not shown to the model.
"""
import re
from dataclasses import dataclass

DOCUMENTS, APIS = "documents", "apis"
_TOPIC = r"(?P<topic>.+?)(?:,?\s+which is/are about\s+(?P<about>.+?))?"
_IF = rf"if a user'?s query pertains to {_TOPIC},?\s+make sure you "
_NOT_ON_TOPIC = re.compile(_IF + "do not use document retrievers", re.I | re.S)
_ONLY_ON_TOPIC = re.compile(_IF + "try answering them by only using document retrievers", re.I | re.S)
_ONLY_FOR = re.compile(rf"only use retrie?vers for {_TOPIC}(?:\.|$)", re.I | re.S)


@dataclass(frozen=True)
class Policy:
    """What a rule allows.

    free                      everything
    only_documents            never the APIs
    no_documents              never the documents
    no_documents_on_topic     no documents if the question is about the topic
    only_documents_on_topic   nothing but documents if the question is about the topic
    documents_only_for_topic  documents only if the question is about the topic
    unknown                   a wording we do not know: nothing is blocked, the model reads the sentence
    """
    kind: str
    topic: str = ""

    @property
    def needs_topic_check(self):
        return self.kind.endswith("_topic")

    def allowed(self, on_topic=False):
        """The sources the agent may use. `on_topic` matters only for the topic rules."""
        both = frozenset({DOCUMENTS, APIS})
        if self.kind == "only_documents" or (self.kind == "only_documents_on_topic" and on_topic):
            return frozenset({DOCUMENTS})
        if self.kind == "no_documents" or (self.kind == "no_documents_on_topic" and on_topic) \
                or (self.kind == "documents_only_for_topic" and not on_topic):
            return frozenset({APIS})
        return both


def parse_policy(text):
    text = " ".join((text or "").split())
    if not text:
        return Policy("free")
    for pattern, kind in ((_NOT_ON_TOPIC, "no_documents_on_topic"), (_ONLY_ON_TOPIC, "only_documents_on_topic"),
                          (_ONLY_FOR, "documents_only_for_topic")):
        found = pattern.search(text)
        if found:
            topic = ": ".join(x.strip(" ,.") for x in (found["topic"], found["about"]) if x)
            return Policy(kind, topic)
    low = text.lower()
    if "do not use document retriever" in low:
        return Policy("no_documents")
    if "use document retriever" in low and "do not use any other" in low:
        return Policy("only_documents")
    return Policy("unknown")  # the loop then shows the sentence to the model and forbids nothing


def source_of(tool_name):
    return DOCUMENTS if "retriev" in tool_name.lower() else APIS


def filter_tools(tools, policy, on_topic=False):
    allowed = policy.allowed(on_topic)
    return [t for t in tools if source_of(t.name) in allowed]
