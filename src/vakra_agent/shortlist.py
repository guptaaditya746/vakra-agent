"""Pick the tools worth showing for one question (BM25 word matching, no model, no download)."""
import math
import re
from collections import Counter

from .policy import DOCUMENTS, source_of

_STOP = set("a an and are as at by did do does each for from get given has have how in is it its many me much of on or "
            "specific that the their this to v1 was were what when where which who with".split())


def words(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text or "")
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("_", " ")):
        if w not in _STOP:
            out.append(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def describe(tool):
    fields = tool.parameters.get("properties", {})
    return " ".join([tool.name, tool.name, tool.description, *fields, *(str(f.get("description", "")) for f in fields.values())])


def shortlist(question, tools, k=20, k1=1.5, b=0.75):
    """The k best matching tools, best first. Document retrievers always stay: their names say little."""
    if len(tools) <= k:
        return list(tools)
    docs = [Counter(words(describe(t))) for t in tools]
    size = [sum(d.values()) for d in docs]
    mean = sum(size) / len(size)
    seen_in = Counter(w for d in docs for w in d)

    def score(i):
        total = 0.0
        for w in set(words(question)):
            tf = docs[i][w]
            if tf:
                rare = math.log(1 + (len(tools) - seen_in[w] + 0.5) / (seen_in[w] + 0.5))
                total += rare * tf * (k1 + 1) / (tf + k1 * (1 - b + b * size[i] / mean))
        return total

    keep = [t for t in tools if source_of(t.name) == DOCUMENTS][:k]
    ranked = sorted((i for i, t in enumerate(tools) if t not in keep), key=lambda i: (-score(i), i))
    return keep + [tools[i] for i in ranked[: k - len(keep)]]
