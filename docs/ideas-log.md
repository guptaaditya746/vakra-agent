# Ideas log (VAKRA)

Start with the public training questions. Keep half the domains for the final check.
See [the run plan](PLAN.md) for setup, scoring and the missing task 1 mapping.

## To try

1. **Can we get valid records for every task?** After installing the project, run the first two commands below without a model. Build the training mapping and start the containers as described in the plan. Then set `MODEL` and `BASE_URL` for a server with tool calling and run the third command.

   ```bash
   bash scripts/get_vakra.sh ../work questions
   python scripts/run_vakra.py --vakra ../work/vakra --check
   python scripts/run_vakra.py --vakra ../work/vakra --split train --task 1 2 3 4 --max-samples 1 --model "$MODEL" --base-url "$BASE_URL"
   ```

   The limit is per domain. Check that each task wrote records. Then check five questions per task with `check_records`. Fix empty files or invalid calls before comparing agents.
2. **How often does the reference agent answer correctly?** Run VAKRA's agent and `plain` on the same development questions with the same model and judge. Record each task's score, refusals, calls per question and elapsed time. Save the question IDs for paired comparisons.
3. **Do rules in code prevent mistakes without causing extra refusals?** Compare `policy` with `plain` on task 4. Count wrong refusals separately on answerable questions. Keep the change if the gain on ruled questions clears zero and the loss on unrestricted questions is at most two percentage points. Record whether the official policy judge was available.
4. **Which calls does the argument check fix?** Compare `arguments` with `plain` on tasks 1–3. Count corrected calls and blocked valid calls. Use tasks 1 and 2 together for the decision.
5. **Does cutting the list to 80 tools help?** Compare `shortlist` with `plain` on tasks 2 and 3 together. For each loss, check whether a required tool was missing or the model chose the wrong one from the list.
6. **Does the combined agent beat the reference?** Freeze the settings and run `full` and VAKRA's agent once on the reserved domains. Report all four scores and their mean. The interval for the mean gain must clear zero.

Resample whole domains. Use the plan's adjusted 98.3% intervals for steps 3–5 above.
After each run, move the idea below with the date, model, result file and decision.

## Tried: worked

| Idea | Result | Note |
| --- | --- | --- |
| Check whether 80 tools cover the training answers | All required tools present for 99% of task 2 and 97% of task 3 | [Tool coverage](../results/shortlist_recall.json). Answer accuracy is still open. |
| Count when the agent must refuse | 120 of 360 training dialogues with rules require refusal | [Training counts](../results/train_profile.json). Check for unnecessary refusals too. |

## Tried: did not work (and why)

No agent comparison has run yet. Record the first failure here, including the task, failing example ID and likely cause.
