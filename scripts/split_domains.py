"""Fix once which training domains may be used for development and which stay untouched for the final check.

  python scripts/split_domains.py --train FOLDER/train        # writes results/domain_split.json

The order comes from a hash of the domain name, so nobody chose it. A domain is on the same side in all four tasks.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def split(domains):
    order = sorted(domains, key=lambda d: hashlib.sha256(f"vakra-split:{d}".encode()).hexdigest())
    half = (len(order) + 1) // 2
    return {"development": sorted(order[:half]), "untouched": sorted(order[half:])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", type=Path, required=True)
    folders = sorted(parser.parse_args().train.glob("capability_*"))
    tasks = {f.name: {p.stem for p in (f / "input").glob("*.json")} for f in folders}
    result = split(set().union(*tasks.values()))
    result["domains_per_task"] = {t: {side: len(d & set(result[side])) for side in ("development", "untouched")} for t, d in tasks.items()}
    (ROOT / "results/domain_split.json").write_text(json.dumps(result, indent=1) + "\n")
    shared = set.intersection(*tasks.values())
    print(json.dumps(result["domains_per_task"], indent=1), "\nin all four tasks and for development:", sorted(shared & set(result["development"])))
