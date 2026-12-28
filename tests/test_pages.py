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


def test_shortlist_numbers():
    recall = json.loads((ROOT / "results" / "shortlist_recall.json").read_text())
    for task in "234":
        row = recall[task]["all_right_tools_in_top"]
        line = f"| {task} | " + " | ".join(f"{100 * row[k]['share']:.0f}%" for k in ("20", "40", "80")) + " |"
        assert line in README and line in NOTES
    assert Settings().shortlist_size == 80


def test_task_1_numbers():
    found = json.loads((ROOT / "results" / "task1_toolsets.json").read_text())
    server, training = found["server_table"], found["training"]
    text = f"{server['of_these_other_tables_than_the_first_question']} of {server['questions_with_column_tools']}"
    assert text in README and text in NOTES
    assert training["in_server_table"] == 0 and max(map(int, training["calls_per_answer"])) == 12 < Settings().max_calls


def test_other_tables_than_the_first_question_are_counted():
    from task1_toolsets import count

    def entry(kind, *names):
        return {"domain": "d", "server_type": kind, "init_args": {"alias_to_table_dict": {n: {"original_table_name": n} for n in names}}}

    out = count({"a": entry("selection", "x"), "b": entry("selection", "x"), "c": entry("selection", "x", "y"), "d": entry("slot_filling", "z")})
    assert out == {"questions": 4, "domains": 1, "questions_with_column_tools": 3, "of_these_other_tables_than_the_first_question": 1}


def test_demo_numbers_in_the_notes():
    assert " → ".join(str(sum(r.values())) for r in table().values()) in NOTES
