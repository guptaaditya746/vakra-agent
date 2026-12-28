import json
from pathlib import Path

from vakra_agent.demo import CASES, TOOLS, play, table
from vakra_agent.loop import Settings

ROOT = Path(__file__).resolve().parents[1]
README, NOTES = ((ROOT / n).read_text(encoding="utf-8") for n in ("README.md", "NOTES.md"))
TASK4 = json.loads((ROOT / "results" / "train_profile.json").read_text())["4"]


def test_counts_on_the_pages_match_the_file():
    refused, total = TASK4["no_tool_and_refused"], TASK4["answers"]
    assert f"{refused} of {total}" in README and f"{refused} of {total}" in NOTES
    assert "no tool" not in TASK4["by_rule"]["free"] and "unknown" not in TASK4["by_rule"]
    assert sum(r.get("no tool", 0) for r in TASK4["by_rule"].values()) == refused == TASK4["sources"]["no tool"]
    assert TASK4["by_rule"]["only_documents"] == {"no tool": 58} and "58 of 58" in NOTES


def test_the_example_on_the_front_page_is_what_the_code_does():
    case = next(c for c in CASES if c.name == "forbidden source")
    with_rule, without = play(case, Settings()), play(case, Settings(False, 0, False, False))
    assert case.question in README and with_rule.answer in README and without.answer in README
    assert (len(without.tools_shown), len(with_rule.tools_shown)) == (len(TOOLS), len(TOOLS) - 1) == (10, 9)


def test_demo_numbers_in_the_notes():
    assert " → ".join(str(sum(r.values())) for r in table().values()) in NOTES
