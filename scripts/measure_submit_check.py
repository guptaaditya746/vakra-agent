"""How often does the submit check reject a CORRECT answer, and how often does it catch a wrong one? No model is used.

  python scripts/measure_submit_check.py --train FOLDER/train        # needs: pip install orjson

The answer files hold 4 GB, so it reads only the smallest ones of each task, one after the other.

Correct answers: the public training answers with their own tool results. Wrong answers: the correct answer of another
question of the same domain. Only totals are saved, in results/submit_check.json.
"""
import argparse
import json
import sys
from pathlib import Path

import orjson

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vakra_agent.loop import REFUSAL  # noqa: E402
from vakra_agent.submit import check_answer, numbers  # noqa: E402


def flat(value):
    """The answer as a model would write it: values, separated by commas."""
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return ", ".join(filter(None, map(flat, value)))
    return "" if value is None else str(value)


def turns(path):
    for record in orjson.loads(Path(path).read_bytes()):
        given = []
        for turn in record["output"]:
            answer, sequence = flat(turn["answer"]), turn.get("sequence") or {}
            given.append(str(turn["query"]))
            yield answer, [orjson.dumps(r).decode() for r in sequence.get("tool_response") or []], list(given)
            given.append(answer)


def one_file(path):
    rows, out = list(turns(path)), dict.fromkeys(("correct", "correct_rejected", "with_number", "with_number_rejected",
                                                  "wrong_number", "wrong_number_caught", "empty_or_refusal"), 0)
    usable = [(a, r, g) for a, r, g in rows if a.strip() and r and a.strip().rstrip(".").lower() != REFUSAL.rstrip(".").lower()]
    out["empty_or_refusal"] = len(rows) - len(usable)
    for i, (answer, results, given) in enumerate(usable):
        rejected = check_answer(answer, results, given, REFUSAL) is not None
        out["correct"] += 1
        out["correct_rejected"] += rejected
        if numbers(answer):
            out["with_number"] += 1
            out["with_number_rejected"] += rejected
        other = usable[(i + 1) % len(usable)][0]
        if numbers(other) and other != answer:
            out["wrong_number"] += 1
            out["wrong_number_caught"] += check_answer(other, results, given, REFUSAL) is not None
    return Path(path).parent.parent.name, out


def chart(data, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = ["1 API chaining", "2 Tool selection", "3 Multi-hop", "4 Multi-hop,\nmulti-source"]
    rows = list(data["tasks"].values())
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.edgecolor": "#e6e6e6"})
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
    for ax, title, part, whole, colour in (
            (axes[0], "Correct answers sent back (lower is better)", "correct_rejected", "correct", "#d9822b"),
            (axes[1], "Wrong numbers caught (higher is better)", "wrong_number_caught", "wrong_number", "#2a6fbb")):
        for y, r in enumerate(rows):
            share = 100 * r[part] / r[whole]
            ax.barh(y, 100, color="#f2f2f2", height=0.6)
            ax.barh(y, share, color=colour, height=0.6)
            inside = share > 50
            ax.text(share - 2 if inside else share + 2, y, f"{share:.0f}%  ({r[part]:,} of {r[whole]:,})", va="center",
                    ha="right" if inside else "left", color="white" if inside else "#333333", fontsize=10)
        ax.set_title(title, loc="left", fontsize=11.5, weight="bold")
        ax.set(xlim=(0, 100), xticks=[])
        ax.tick_params(length=0)
        for side in ax.spines.values():
            side.set_visible(False)
    axes[0].set_yticks(range(4), names, fontsize=10.5)
    axes[0].invert_yaxis()
    fig.text(0.01, 0.02, "Public VAKRA training answers, smallest files of each task. A wrong number is the correct answer of another question. No model was run.",
             fontsize=8.5, color="#666666")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=150)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--max-mb", type=float, default=60, help="read at most this much for each task")
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    totals = {}
    for folder in sorted(args.train.glob("capability_*")):
        files, used = sorted((folder / "output").glob("*.json"), key=lambda p: p.stat().st_size), 0
        for number, path in enumerate(files):
            used += path.stat().st_size / 1e6
            if used > args.max_mb and number:
                break
            task, out = one_file(path)
            row = totals.setdefault(task, {"domains": 0, "domains_in_all": len(files), **dict.fromkeys(out, 0)})
            row["domains"] += 1
            for k, v in out.items():
                row[k] += v
    data = {"what": "submit check on the smallest public training files, totals only", "tasks": dict(sorted(totals.items()))}
    (ROOT / "results/submit_check.json").write_text(json.dumps(data, indent=1) + "\n")
    if args.chart:
        chart(data, ROOT / "docs/figures/submit_check.png")
    for task, r in data["tasks"].items():
        print(f"{task} ({r['domains']} of {r['domains_in_all']} domains): correct rejected {r['correct_rejected']}/{r['correct']}"
              f" (with a number: {r['with_number_rejected']}/{r['with_number']}), wrong number caught {r['wrong_number_caught']}/{r['wrong_number']}")


if __name__ == "__main__":
    main()
