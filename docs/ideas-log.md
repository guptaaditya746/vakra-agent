# Ideas log (VAKRA)

## To try

Start with the [main run plan](PLAN.md). Split training domains before running any comparisons. Use the same model, judge, questions and call budget for each pair. The first experiment follows the plan. Develop the extensions separately and reserve fresh domains for confirmation.

### 1. Can the agent enforce rules without refusing answerable questions?

Run VAKRA’s reference agent, `plain` and `policy` on task 4. Separate required refusals, false refusals, forbidden calls and correct answers. For a diagnostic set, pair each ruled question with an unrestricted version and independently check both answers. Keep these pairs outside the official score.

**Decision.** Use the plan’s domain bootstrap and adjusted 98.3% interval for policy versus plain. Require a positive lower bound on ruled questions and at most two points lost on unrestricted questions. Mark compliance provisional until the policy judge is available.

### 2. Can a second search recover missing tools halfway through a task?

Build a retriever that updates the list after each tool response using new entity names and required argument types. Compare the static 80, refreshed 80 and full eligible list on tasks 2 and 3. Apply policy filters on every refresh. Log whether each missed tool was absent or simply overlooked.

**Decision.** Keep the refresh if paired end-to-end accuracy beats static retrieval across held-out domains at the same token budget. Report tool coverage, latency and policy violations alongside accuracy.

### 3. Can the agent repair a broken chain without starting over?

Track which response supplied each argument. On a type error or empty result, rewind to the earliest unsupported argument and retry once. Compare with blind retry and argument validation alone on tasks 1–3. Replay fixed failure cases first, then test natural failures on new domains.

**Decision.** Require more completed tasks per fixed call budget with no increase in forbidden calls. Freeze the best design before comparing its four-task mean with the reference on untouched domains.

After each run, record the date, revision, split, compute used, paired scores, uncertainty and artifact link. Move the idea to the matching section below. Keep inconclusive results labelled as such.

## Run setup

1. **Can we get valid records for every task?** After installing the project, run the first two commands below without a model. Build the training mapping and start the containers as described in the plan. Set `MODEL` and `BASE_URL` for a server with tool calling. Set `TASK` and `DOMAIN` to a training task and one of its development domains. Repeat the third command for each task.

   ```bash
   bash scripts/get_vakra.sh ../work questions
   python scripts/run_vakra.py --vakra ../work/vakra --check
   python scripts/run_vakra.py --vakra ../work/vakra --split train --task "${TASK:?}" --domain "${DOMAIN:?}" --max-samples 1 --model "$MODEL" --base-url "$BASE_URL"
   ```

   The limit is per domain. Restrict the trial to development domains with repeated `--domain` flags. Check that each task wrote records. Then check five questions per task with `check_records`. Fix empty files or invalid calls before comparing agents.

## Tried: worked

| Idea | Result | Note |
| --- | --- | --- |
| Shortlist 80 tools | All required tools present in 99% of task 2 and 97% of task 3 training cases | [Coverage](../results/shortlist_recall.json) measures retrieval only. |
| Count required refusals | 120 of 360 ruled training dialogues require refusal | [Training profile](../results/train_profile.json) |

## Tried: did not work (and why)

No benchmark comparison recorded yet.
