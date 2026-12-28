# Results

| File | What it holds | Real or made up | Rebuild with |
|---|---|---|---|
| `train_profile.json` | How many tool calls and which sources the public training answers of tasks 2, 3 and 4 use, and how tool rules change that | **real data, counted. No model was run** | `bash scripts/get_vakra.sh ../work questions`, then `python scripts/profile_train.py --data ../work/train --chart` |

There is **no benchmark score** here yet. The chart `docs/figures/demo.png` comes from a made-up library and a pretend model.
