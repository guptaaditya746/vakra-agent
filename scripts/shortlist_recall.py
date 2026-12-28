"""How often does the shortlist keep the right tools? Real questions and real tool lists, no model, no container. CPU, about a minute.

  python scripts/shortlist_recall.py --vakra ../work/vakra --data ../work/train --chart

The tool lists are read from the source code of the VAKRA server (name, summary, argument names and descriptions), without running it.
Writes totals to results/shortlist_recall.json.
"""
import argparse
import ast
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

from profile_train import FOLDERS, last_calls  # noqa: E402
from vakra_agent.loop import Tool  # noqa: E402
from vakra_agent.policy import DOCUMENTS, source_of  # noqa: E402
from vakra_agent.shortlist import shortlist  # noqa: E402

SIZES = (5, 10, 20, 40, 80)


def _text(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def read_tools(path):
    """The tools of one domain, from its server file."""
    tools = []
    for f in ast.parse(path.read_text(encoding="utf-8")).body:
        if not isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for d in f.decorator_list:
            keys = {k.arg: _text(k.value) for k in getattr(d, "keywords", [])}
            if keys.get("operation_id"):
                fields = {}
                for arg, default in zip(f.args.args[::-1], f.args.defaults[::-1]):
                    about = [_text(k.value) for k in getattr(default, "keywords", []) if k.arg == "description"]
                    fields[arg.arg] = {"description": about[0] if about else ""}
                tools.append(Tool(keys["operation_id"], keys.get("summary", ""), {"properties": fields}))
    return tools


def one_file(job):
    task, file, server = job
    rows = json.loads(Path(file).read_text(encoding="utf-8"))
    path = Path(server) / f"{Path(file).stem}.py"
    out = {"tools": 0, "questions": [], "skipped": 0}
    tools = read_tools(path) if path.exists() else []
    names = {t.name for t in tools}
    out["tools"] = len(tools)
    for r in rows:
        need = [c["name"] for c in last_calls(r) if source_of(c["name"]) != DOCUMENTS]
        if not need:
            continue
        if not set(need) <= names:
            out["skipped"] += 1
            continue
        turns = [t["query"] for t in r["output"]]
        ranked = [t.name for t in shortlist(turns[-1], tools, len(tools) - 1)] if len(tools) > 1 else [t.name for t in tools]
        out["questions"].append([ranked.index(n) + 1 if n in ranked else len(tools) for n in need])
    return task, Path(file).stem, out


def interval(domains, k, seed=0, reps=2000):
    """95% interval of the share of questions with every right tool in the top k; draws whole domains."""
    counts = [(sum(max(q) <= k for q in d), len(d)) for d in domains if d]
    rng, draws = random.Random(seed), []
    for _ in range(reps):
        picked = [counts[rng.randrange(len(counts))] for _ in counts]
        draws.append(sum(a for a, _ in picked) / sum(b for _, b in picked))
    draws.sort()
    return [round(draws[int(reps * 0.025)], 3), round(draws[int(reps * 0.975)], 3)]


def chart(result):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4.6))
    looks = {"2": ("#247ce0", "Task 2: one tool", 102), "4": ("#00b894", "Task 4: tools + documents", 96), "3": ("#f4722f", "Task 3: several steps", 90)}
    for task, (colour, name, height) in looks.items():
        top = result[task]["all_right_tools_in_top"]
        share = [100 * top[str(k)]["share"] for k in SIZES]
        ax.fill_between(SIZES, [100 * top[str(k)]["interval"][0] for k in SIZES], [100 * top[str(k)]["interval"][1] for k in SIZES], color=colour, alpha=0.15, lw=0)
        ax.plot(SIZES, share, "o-", color=colour, lw=2)
        ax.annotate(f"{name}, {share[-1]:.0f}%", (SIZES[-1], share[-1]), xytext=(84, height), color=colour, va="center", fontsize=10)
        ax.annotate(f"{share[2]:.0f}%", (20, share[2]), xytext=(0, 9), textcoords="offset points", ha="center", color=colour, fontweight="bold")
    ax.axvline(20, color="#bbbbbb", ls=":", lw=1, zorder=0)
    ax.set_xticks(SIZES)
    ax.set(ylim=(0, 105), xlim=(3, 118), xlabel="Tools shown to the model", ylabel="Questions with every needed tool in the list (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("A list of 20 tools hides a needed tool too often", loc="left", fontweight="bold", fontsize=13)
    fig.text(0.01, 0.01, "Public training questions, real tool lists, word matching (BM25). No model was run. Bands: 95% intervals over domains.", fontsize=8, color="#666666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(ROOT / "docs" / "figures" / "shortlist.png", dpi=160)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vakra", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--chart", action="store_true")
    args = parser.parse_args()
    server = args.vakra / "environment" / "m3" / "rest" / "server"
    jobs = [(t, str(f), str(server)) for t, name in FOLDERS.items() for f in sorted((args.data / name / "output").glob("*.json"))]
    with ProcessPoolExecutor(args.workers) as pool:
        done = list(pool.map(one_file, jobs))
    result = {}
    for task in FOLDERS:
        mine = [o for t, _, o in done if t == task]
        domains = [o["questions"] for o in mine]
        questions = [q for d in domains for q in d]
        sizes = sorted(o["tools"] for o in mine if o["questions"])
        result[task] = {"domains": len(sizes), "questions": len(questions), "skipped_tool_not_in_code": sum(o["skipped"] for o in mine),
                        "tools_per_domain": {"smallest": sizes[0], "middle": sizes[len(sizes) // 2], "largest": sizes[-1]},
                        "all_right_tools_in_top": {str(k): {"share": round(sum(max(q) <= k for q in questions) / len(questions), 3), "interval": interval(domains, k)}
                                                   for k in SIZES},
                        "first_right_tool_in_top": {str(k): round(sum(q[0] <= k for q in questions) / len(questions), 3) for k in SIZES},
                        "last_right_tool_in_top": {str(k): round(sum(q[-1] <= k for q in questions) / len(questions), 3) for k in SIZES}}
    (ROOT / "results" / "shortlist_recall.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    if args.chart:
        chart(result)


if __name__ == "__main__":
    main()
