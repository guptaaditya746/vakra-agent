#!/usr/bin/env bash
# Get VAKRA at the commit this repo was written against, into a folder outside this repo. Its licence is CC BY-NC-SA 4.0.
# Usage: bash scripts/get_vakra.sh FOLDER [questions]     "questions" also fetches the public training questions (about 150 MB)
# The databases (about 27 GB) and document indexes (about 8 GB) come later, with VAKRA's own "make download".
set -euo pipefail
COMMIT=565784f9a8b8759cc552e03c774c20fc23d78692
target=${1:?give a folder outside this repo}; mkdir -p "$target"; target=$(cd "$target" && pwd)
case "$target/" in "$(cd "$(dirname "$0")/.." && pwd)"/*) echo "choose a folder outside this repo"; exit 1;; esac
if [ ! -d "$target/vakra/.git" ]; then
  git init -q "$target/vakra"
  git -C "$target/vakra" fetch -q --depth 1 https://github.com/IBM/vakra.git "$COMMIT"
  git -C "$target/vakra" checkout -q FETCH_HEAD
fi
[ "$(git -C "$target/vakra" rev-parse HEAD)" = "$COMMIT" ] || { echo "the folder holds another version of VAKRA"; exit 1; }
echo "VAKRA $COMMIT is in $target/vakra"
if [ "${2:-}" = questions ]; then
  python3 - "$target" <<'PY'
import json, pathlib, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
base = "https://huggingface.co/datasets/ibm-research/VAKRA/resolve/main/"
listing = "https://huggingface.co/api/datasets/ibm-research/VAKRA/tree/main/train?recursive=true&limit=1000"
def fetch(item):
    path = pathlib.Path(sys.argv[1]) / item["path"]
    if not path.exists() or path.stat().st_size != item["size"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(base + item["path"], timeout=120).read())
files = [x for x in json.load(urllib.request.urlopen(listing, timeout=60)) if x["type"] == "file" and x["path"].endswith(".json")]
with ThreadPoolExecutor(8) as pool:
    list(pool.map(fetch, files))
print(len(files), "question files are in", sys.argv[1] + "/train")
PY
fi
