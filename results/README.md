# Results

| File | What it holds | Real or made up | Rebuild with |
|---|---|---|---|
| `train_profile.json` | How many tool calls and which sources the public training answers of tasks 2, 3 and 4 use, and how tool rules change that | **real data, counted. No model was run** | `bash scripts/get_vakra.sh ../work questions`, then `python scripts/profile_train.py --data ../work/train --chart` |
| `shortlist_recall.json` | How often the needed tools are in the shortlist, tasks 2 to 4 | **real questions and tool lists. No model was run** | `python scripts/shortlist_recall.py --vakra ../work/vakra --data ../work/train --chart` |
| `task1_toolsets.json` | How often the tables, and so the tools, change between task 1 questions; calls per answer | **real data, counted. No server was run** | `python scripts/task1_toolsets.py --vakra ../work/vakra --data ../work/train` |
| `submit_check.json` | How often the submit check sends back a correct answer, and how often it catches a wrong number | **real answers, smallest files of each task. No model was run** | `python scripts/measure_submit_check.py --train ../work/train --chart` |
| `domain_split.json` | Which training domains are for development and which stay untouched for the final check. Fixed on 29 December 2026, before any run with a real model | names only, order from a hash | `python scripts/split_domains.py --train ../work/train` |
| `development.json` | First run with a real 7B model: right answers and paired differences for each version of the agent. Task 1 and part of task 2 are incomplete | **real model, development questions, our own scoring** | `python scripts/run_vakra.py` for each version, then `scripts/compare_arms.py` and `scripts/plot_development.py` |

There is **no official benchmark score** here yet. The chart `docs/figures/demo.png` comes from a made-up library and a pretend model.
