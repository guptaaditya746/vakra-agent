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

## Before the first run

- [ ] **Register** for the evaluation data ([form](https://forms.gle/2MLpxaU1kcD1SbCm7)) and join the mailing list. Only the participant can do this.
- [ ] **Find a machine that can run the containers.** VAKRA needs Docker or Podman, at least 8 GB of memory for them, and about 35 GB of disk.
      On a shared cluster without user namespaces, Podman may not work. Then use a private machine or a cloud VM.
- [ ] **Choose a model server.** Any server with the OpenAI chat format works, for example vLLM or Ollama. Tool calling must be switched on.
- [ ] **Ask for the policy judge.** The official check of tool rules is not in the public code. The evaluator README says to request it in an issue.
- [ ] **Choose the answer judge.** The organisers use `openai/gpt-oss-120b`. With another judge, our scores are not comparable with theirs.

## Commands

```bash
bash scripts/get_vakra.sh ../work questions                 # VAKRA at a fixed commit, and the public questions
python scripts/run_vakra.py --vakra ../work/vakra --check   # our agent fits into their runner (no data, no model)
# then, in ../work/vakra: make download && make build && docker compose up -d
python scripts/run_vakra.py --vakra ../work/vakra --capability 4 --domain airline --max-samples 5 --model NAME --base-url URL   # small run first
```

## Data split

The public training set has answers. We split it **by domain**, because questions of one domain share a database:
half of the domains for choosing settings, the other half for one final check. The test set is used once.

## Experiments, in this order

| # | Question | Compare | Counts as a success if |
|---|---|---|---|
| 0 | Does everything run? | 5 questions per task | all result files pass `check_records`, no crash |
| 1 | What is the baseline? | VAKRA's own agent, same model | no rule, this is the reference |
| 2 | **Do rules in code help on task 4?** | `policy` against `plain` | more right answers on questions with a rule, 95% interval above zero, **and** no loss above 2 points on questions without a rule |
| 3 | Does the argument check help? | `arguments` against `plain`, tasks 1 to 3 | interval above zero on tasks 1 and 2 together |
| 4 | Do fewer tools help? | `shortlist` against `plain`, task 2 | interval above zero. Also report how often the right tool was in the list |
| 5 | Does everything together hold? | `full` against baseline, on the unused half of the domains | average of the four tasks higher, interval above zero |

- Intervals draw whole **domains** again and again, not single questions.
- Experiments 2 to 4 are three tests, so each interval is widened (98.3% instead of 95%).
- Failures are reported in the same table.

## Risks

- **Refusing too often.** In the public training answers, a rule "only use documents" always led to a refusal (58 of 58). An agent could learn to refuse
  without looking. That would be a shortcut, and the test set may differ. Our agent must search the allowed documents first.
- **The topic check can be wrong.** "Is this question about X?" is answered by the model. A wrong yes blocks a tool that is needed.
- **A shortlist can hide the right tool.** Experiment 4 measures this directly.
- **The judge is a model.** It can be wrong, and it can prefer a style.
