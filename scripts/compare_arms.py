"""Compare versions of the agent on the public training questions, by fixed rules. This is NOT the official judge.

  python scripts/compare_arms.py --train FOLDER/train --runs FOLDER/runs --out results/development.json

Right = every value of the known answer stands in our answer (a rounded number counts), and a refusal exactly when a
refusal is right. Differences are paired by question; the intervals draw whole domains. Only totals are saved.
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vakra_agent.submit import numbers  # noqa: E402

POOLED = {"arguments": (1, 2), "submit": (1, 2, 3, 4)}  # the task sets named in the success rules of docs/PLAN.md
TASKS = {1: "bi_apis", 2: "dashboard_apis", 3: "multihop_reasoning", 4: "multiturn"}


def refuses(text):
    text = str(text).lower().replace("cannot", "can not").replace("can't", "can not")
    return "can not answer" in text


def leaves(value):
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [x for v in value for x in leaves(v)]
    return [] if value is None or str(value).strip() == "" else [value]


def right(ours, known):
    if refuses(known) or refuses(ours):
        return refuses(known) and refuses(ours)
    values, text = leaves(known), " ".join(str(ours).lower().split())
    have = [v for v, _ in numbers(ours)]
    for value in values:
        wanted = numbers(value)
        if len(wanted) == 1 and str(value).strip().lstrip("-").replace(",", "").replace(".", "", 1).isdigit():
            exact = wanted[0][0]
            if not any(abs(exact - v) <= 0.5 * 10 ** -d + 1e-9 for v, d in numbers(ours) if d) and exact not in have:
                return False
        elif " ".join(str(value).lower().split()) not in text:
            return False
    return bool(values)


def known_answers(train, task, domains, cache):
    """{uuid: [answer of the last turn, has a rule]}. The files are large, so the small part we need is kept in `cache`."""
    path = cache / f"known_task{task}.json"
    if not path.exists():
        import orjson
        found = {}
        for domain in domains:
            file = train / f"capability_{task}_{TASKS[task]}" / "output" / f"{domain}.json"
            if file.exists():
                for q in orjson.loads(file.read_bytes()):
                    found[q["uuid"]] = [q["output"][-1]["answer"], bool(str(q.get("additional_instructions") or "").strip())]
        path.write_text(json.dumps(found, default=str))
    return json.loads(path.read_text())


def interval(by_domain, draws=4000, level=0.95):
    """Mean of paired differences and its interval; `by_domain`: {domain: [differences]}."""
    groups, chance = [v for v in by_domain.values() if v], random.Random(0)
    means = []
    for _ in range(draws):
        pick = [x for g in chance.choices(groups, k=len(groups)) for x in g]
        means.append(sum(pick) / len(pick))
    means.sort()
    cut = int(draws * (1 - level) / 2)
    every = [x for g in groups for x in g]
    return {"value": round(sum(every) / len(every), 4), "interval": [round(means[cut], 4), round(means[-cut - 1], 4)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--side", choices=("development", "untouched"), default="development")
    parser.add_argument("--level", type=float, default=0.9875, help="wider than 95%% because the plan has four tests")
    args = parser.parse_args()
    domains = json.loads((ROOT / "results/domain_split.json").read_text())[args.side]
    result = {"what": f"{args.side} domains, scored by fixed rules, not by the official judge", "interval_level": args.level, "tasks": {}}
    pools = {arm: {} for arm in POOLED}
    for task in TASKS:
        marks = {}
        for folder in sorted(args.runs.glob(f"task{task}_*")):
            known = known_answers(args.train, task, domains, args.runs)
            marks[folder.name.split("_", 1)[1]] = {
                r["uuid"]: (right(r["output"][-1]["answer"] if r["output"] else "", known[r["uuid"]][0]), r["domain"], known[r["uuid"]][1],
                            refuses(r["output"][-1]["answer"] if r["output"] else ""), r["status"] == "success", refuses(known[r["uuid"]][0]))
                for f in folder.glob("*.json") if not f.name.endswith("_tools.json") for r in json.loads(f.read_text())}
        rows = {}
        for arm, m in marks.items():
            n = len(m)
            rows[arm] = {"questions": n, "right": round(sum(x[0] for x in m.values()) / n, 4), "refused": sum(x[3] for x in m.values()),
                         "refusal_was_right": sum(x[3] and x[5] for x in m.values()), "failed": sum(not x[4] for x in m.values())}
            if arm != "plain" and "plain" in marks:
                both = [u for u in m if u in marks["plain"]]
                for u in both if task in POOLED.get(arm, ()) else ():
                    pools[arm].setdefault(m[u][1], []).append(m[u][0] - marks["plain"][u][0])
                for name, keep in (("all", both), ("with_rule", [u for u in both if m[u][2]]), ("without_rule", [u for u in both if not m[u][2]])):
                    if keep and (task == 4 or name == "all"):
                        groups = {}
                        for u in keep:
                            groups.setdefault(m[u][1], []).append(m[u][0] - marks["plain"][u][0])
                        rows[arm][f"minus_plain_{name}"] = {"questions": len(keep), **interval(groups, level=args.level)}
        if rows:
            result["tasks"][str(task)] = rows
    result["pooled_minus_plain"] = {arm: {"tasks": POOLED[arm], "questions": sum(map(len, g.values())), **interval(g, level=args.level)}
                                    for arm, g in pools.items() if g}
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
