"""Count what the public VAKRA training answers look like. Totals only: no questions, rules or answers are saved.

  python scripts/profile_train.py --data FOLDER_WITH_train --out results/train_profile.json [--chart]
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vakra_agent.loop import REFUSAL  # noqa: E402
from vakra_agent.policy import parse_policy, source_of  # noqa: E402

FOLDERS = {"2": "capability_2_dashboard_apis", "3": "capability_3_multihop_reasoning", "4": "capability_4_multiturn"}


def last_calls(row):
    s = row["output"][-1]["sequence"]
    return [c for part in (s if isinstance(s, list) else [s]) for c in part.get("tool_call", [])]


def used(calls):
    return "+".join(sorted({source_of(c["name"]) for c in calls})) or "no tool"


def profile(folder):
    out = {}
    for number, name in FOLDERS.items():
        rows = [r for f in sorted((folder / name / "output").glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
        out[number] = {"answers": len(rows), "calls_in_last_turn": dict(sorted(Counter(str(len(last_calls(r))) for r in rows).items())),
                       "sources": dict(sorted(Counter(used(last_calls(r)) for r in rows).items()))}
        if number == "4":
            table, refused = {}, 0
            for r in rows:
                kind, calls = parse_policy(r.get("additional_instructions")).kind, last_calls(r)
                table.setdefault(kind, Counter())[used(calls)] += 1
                refused += not calls and REFUSAL in str(r["output"][-1]["answer"])
            out[number]["by_rule"] = {k: dict(sorted(v.items())) for k, v in sorted(table.items())}
            out[number]["no_tool_and_refused"] = refused
    return out


def chart(data, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = {"free": "No rule", "no_documents": "Never use documents", "only_documents": "Only use documents",
             "no_documents_on_topic": "No documents\nfor one topic",
             "only_documents_on_topic": "Only documents\nfor one topic"}
    parts = [("apis", "answered with APIs", "#257de0"), ("apis+documents", "answered with APIs and documents", "#00b894"),
             ("no tool", 'right answer: "I can not answer."', "#f47230")]
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#e6e6e6"})
    fig, ax = plt.subplots(figsize=(10.5, 4.5))
    for y, kind in enumerate(names):
        row, x = data["4"]["by_rule"].get(kind, {}), 0
        total = sum(row.values())
        for key, label, colour in parts:
            share = 100 * row.get(key, 0) / total
            ax.barh(y, share, left=x, color=colour, height=0.62, label=label if y == 0 else None)
            if share >= 4:
                ax.text(x + share / 2, y, f"{share:.0f}%", ha="center", va="center", color="white", fontsize=10.5, weight="bold")
            x += share
        ax.text(101, y, f"{total} questions", va="center", fontsize=9.5, color="#666666")
    ax.set_yticks(range(len(names)), names.values(), fontsize=10.5)
    ax.set(xlim=(0, 117), ylim=(4.5, -0.95), xticks=[])
    ax.legend(frameon=False, ncols=3, loc="upper left", bbox_to_anchor=(-0.01, 1.02), fontsize=9.5, handlelength=1)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(length=0)
    fig.suptitle("A tool rule often makes a refusal the right answer", x=0.01, ha="left", fontsize=13, weight="bold")
    fig.text(0.01, 0.02, f"Public VAKRA training answers, task 4, last turn of {data['4']['answers']} dialogues. Counted, no model was run.", fontsize=8.5, color="#666666")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=160)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "train_profile.json")
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    if args.data:
        args.out.write_text(json.dumps(profile(args.data), indent=1) + "\n", encoding="utf-8")
    result = json.loads(args.out.read_text(encoding="utf-8"))
    print(json.dumps(result, indent=1))
    if args.chart:
        chart(result, ROOT / "docs" / "figures" / "train_rules.png")
