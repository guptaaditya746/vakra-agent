# Plan for the main run

**Status: nothing here has been run on the benchmark.** The rules below are fixed before any result exists.

## Dates (checked on 28 December 2026)

| When | What | Source |
|---|---|---|
| 10 January 2027 | Test set for SemEval is released | [VAKRA README](https://github.com/IBM/vakra) |
| January 2027 | Evaluation window. The exact last day is not on the task page | [Important dates](https://sites.google.com/view/vakrasemeval2027/important-dates) |
| February 2027 | System paper | same |

Not published yet, or not found: which models are allowed, how many submissions, and the exact submission page. The organisers announce this on the
[mailing list](https://groups.google.com/g/vakra-advanced).

## We enter all four tasks

The final score is the plain average of the four tasks. A task that we skip would cost up to a quarter of the score, so every experiment reports all four.

| Task | Public training questions | Training run possible? |
|---|---:|---|
| 1 API chaining | 1,324 | Only after an extra step, see below |
| 2 Tool selection | 1,860 | Yes |
| 3 Multi-hop | 346 | Yes |
| 4 Multi-hop, multi-source | 898 | Yes |

## Before the first run

- [ ] **Register** for the evaluation data ([form](https://forms.gle/2MLpxaU1kcD1SbCm7)) and join the mailing list. Only the participant can do this.
- [ ] **Find a machine that can run the containers.** VAKRA needs Docker or Podman, at least 8 GB of memory for them, and about 35 GB of disk.
      On a shared cluster, Podman may not work. Then `scripts/local_servers.py` starts the same tool servers as normal processes.
      Tried on 29 December 2026: all four tasks ran from question to result file with a pretend model. The servers need `mcp<2` and `sentence-transformers>=5`.
- [ ] **Make the task 1 table for the training questions.** VAKRA's server looks up every question in `environment/configs/mcp_tool_universe_id_mapping.yaml`.
      None of the 1,324 training questions is in it. Their script `generate_task_1_tool_universe_mapping.py` builds the table from answer files, but it reads
      the test folder: point it at the training folder, in the separate VAKRA checkout.
- [ ] **Choose a model server.** Any server with the OpenAI chat format works, for example vLLM or Ollama. Tool calling must be switched on.
- [ ] **Ask for the policy judge.** The official check of tool rules is not in the public code. The evaluator README says to request it in an issue.
- [ ] **Choose the answer judge.** The organisers use `openai/gpt-oss-120b`. With another judge, our scores are not comparable with theirs.

## Commands

```bash
bash scripts/get_vakra.sh ../work questions                 # VAKRA at a fixed commit, and the public questions
python scripts/run_vakra.py --vakra ../work/vakra --check   # our agent fits into their runner (no data, no model)
# then, in ../work/vakra: make download && make build && docker compose up -d
python scripts/run_vakra.py --vakra ../work/vakra --task 1 2 3 4 --max-samples 1 --model NAME --base-url URL   # small run first
# add --wandb to watch any run live: counts and times only
```

## Data split

The public training set has answers. We split it **by domain**, because questions of one domain share a database:
half of the domains for choosing settings, the other half for one final check. The test set is used once.
The two halves are fixed in `results/domain_split.json`; the order comes from a hash of the name, so nobody chose it.

## Experiments, in this order

| # | Question | Compare | Counts as a success if |
|---|---|---|---|
| 0 | Does everything run? | 5 questions per task | all result files pass `check_records`, no crash |
| 1 | What is the baseline? | VAKRA's own agent, same model | no rule, this is the reference |
| 2 | **Do rules in code help on task 4?** | `policy` against `plain` | more right answers on questions with a rule, 95% interval above zero, **and** no loss above 2 points on questions without a rule |
| 3 | Does the argument check help? | `arguments` against `plain`, tasks 1 to 3 | interval above zero on tasks 1 and 2 together |
| 4 | Do fewer tools help? | `shortlist` (80 tools) against `plain`, tasks 2 and 3 together | interval above zero. Also report how often all needed tools were in the list |
| 4b | Does the submit check help? | `submit` against `plain`, all four tasks | interval above zero. Also report how often a correct answer was sent back |
| 5 | Does everything together hold? | `full` against baseline, on the unused half of the domains | average of the four tasks higher, interval above zero |

- Intervals draw whole **domains** again and again, not single questions.
- Experiments 2 to 4b are four tests, so each interval is widened (98.75% instead of 95%). 4b was added on 29 December 2026, before any run with a real model.
- Failures are reported in the same table.

### First development run (written on 29 December 2026, before it started)

- **What:** the versions `plain`, `policy` (task 4 only), `arguments`, `submit` and `full` on the first 10 questions of each development domain.
- **Model:** Qwen2.5-7B-Instruct, 4-bit version, temperature 0, one server for all versions.
- **Changed after two minutes, before any score was looked at:** the full tool list is longer than this model can read (32,768 tokens), so most questions failed in every
  version without a shortlist. Now every version sees the same 80 tools (`--shortlist 80`). So this run says nothing about the shortlist itself (experiment 4).
- **Scoring:** fixed rules in `scripts/compare_arms.py`, because the official judge does not fit on our GPU. So these are **not** benchmark scores.
- **Use:** the success rules above are applied, but a "yes" here only earns a place in the final check on the untouched domains.
- **Known before the start:** one question per task was tried on the domain `disney`. It led to two new checks: a tool name used as a value (part of `arguments`),
  and giving up without any call (part of `submit`). `disney` stays in the development half.
- **Result:** experiment 2 is a success, 3 and 4b are not proven. The run was stopped early: task 1 got stuck in one huge table join, and `arguments` on task 4 did not run.
  Details: NOTES.md, section 5b.

## Risks

- **Refusing too often.** In the public training answers, a rule "only use documents" always led to a refusal (58 of 58). An agent could learn to refuse
  without looking. That would be a shortcut, and the test set may differ. Our agent must search the allowed documents first.
- **The topic check can be wrong.** "Is this question about X?" is answered by the model. A wrong yes blocks a tool that is needed.
- **A shortlist can hide the right tool.** With 80 tools this happens in 1% (task 2) to 3% (task 3) of the training questions. Experiment 4 measures the effect.
- **Task 1 tools change with the question.** Our bridge reads the list again each time. Check in the first small run that this works with the real server.
- **The judge is a model.** It can be wrong, and it can prefer a style.
