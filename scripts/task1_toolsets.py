"""Task 1: how often is a tool list that is read only once per domain out of date?

  python scripts/task1_toolsets.py --vakra ../work/vakra --data ../work/train      # needs pyyaml; a few seconds

VAKRA's runner reads the tool list once per domain, before it loads the first question. In one of the two tool sets, the server
builds one tool per column of the tables that belong to the question. So other tables mean other tools.
This is counted from the server's own table of questions; no server was run. Writes totals to results/task1_toolsets.json.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]


def tables(entry):
    return tuple(sorted(t["original_table_name"] for t in entry["init_args"]["alias_to_table_dict"].values()))


def count(table):
    """The first entry of a domain is what the server loads at the start."""
    domains = defaultdict(list)
    for entry in table.values():
        domains[entry["domain"]].append(entry)
    column_tools = [(e, d[0]) for d in domains.values() for e in d if e.get("server_type") == "selection"]
    return {"questions": len(table), "domains": len(domains), "questions_with_column_tools": len(column_tools),
            "of_these_other_tables_than_the_first_question": sum(tables(e) != tables(first) for e, first in column_tools)}


def main():
    from profile_train import last_calls
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--vakra", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    path = args.vakra / "environment" / "configs" / "mcp_tool_universe_id_mapping.yaml"
    table = yaml.load(path.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    rows = [r for f in sorted((args.data / "capability_1_bi_apis" / "output").glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    lengths = Counter(len(last_calls(r)) for r in rows)
    out = {"server_table": count(table),
           "training": {"answers": len(rows), "in_server_table": sum(r["uuid"] in table for r in rows),
                        "calls_per_answer": {str(k): lengths[k] for k in sorted(lengths)}}}
    (ROOT / "results" / "task1_toolsets.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
