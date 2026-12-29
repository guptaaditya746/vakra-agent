# VAKRA Agent: interview notes

**How to use this page:** look at the picture, explain it out loud, then read the text. Each picture is one idea.

[1 The project](#1-the-project-in-five-sentences) · [2 The benchmark](#2-what-vakra-tests) · [3 What the data told me](#3-what-the-data-told-me) · [4 The four parts](#4-the-four-parts) ·
[5 How it plugs in](#5-how-it-plugs-into-their-code) · [6 Limits](#6-limits) · [7 Questions](#7-interview-questions) · [8 Interview kit](#8-interview-kit) · [9 Code to explain](#9-functions-to-explain-line-by-line)

## 1. The project in five sentences

1. VAKRA is a benchmark where an AI agent must answer questions with thousands of tools, sometimes under a written rule.
2. I counted the public training answers and found that in 120 of 789 dialogues of its hardest task the right answer is a refusal, a third of the 360 that have a rule.
3. So I built an agent that enforces the rule in code, repairs small mistakes in tool calls, and does not answer without evidence.
4. Every part can be switched off, so I can measure what it adds.
5. First development run with a real 7B model: **rules in code gave 16 points more right answers** on questions with a rule. There is still no official benchmark score.

## 2. What VAKRA tests

```mermaid
flowchart TB
    V["VAKRA<br/>over 8,000 tools, 62 domains"] --> C1["Task 1: chain calls<br/>filter, sort, count"]
    V --> C2["Task 2: find the right tool<br/>among more than 150"]
    V --> C3["Task 3: several steps<br/>result of A is input of B"]
    V --> C4["Task 4: tools + documents<br/>+ a written rule, several turns"]
```

The official scorer checks in this order, and an early failure ends it:

```mermaid
flowchart LR
    A["Rule followed?<br/>task 4 only"] --> B["Tool results right?<br/>calls are run again"] --> C["Answer right and<br/>supported by tool results?"] --> D["1 point"]
    A -- no --> X["0 points"]
    B -- no --> X
    C -- no --> X
```

- **The calls are run again.** A right answer with invented tool results gets no point.
- **The final score** is the plain average of the four tasks ([source](https://huggingface.co/blog/ibm-research/vakra-benchmark-analysis)).
- **SemEval 2027 Task 11** uses this benchmark. The test set comes on 10 January 2027.

## 3. What the data told me

![Rules and refusals](docs/figures/train_rules.png)

- **120 of 789** training answers of task 4 use no tool, and all of them say "I can not answer."
- **All 120 have a rule.** Without a rule, there is no refusal in 429 dialogues.
- **"Only use documents"** ends in a refusal 58 of 58 times. "Only documents for one topic" does so 62 of 134 times.
- **My mistake on the way:** my first parser did not know one of the rule wordings, and 134 dialogues landed in "unknown". I saw it because I counted on real data and not only on my own examples.

```mermaid
flowchart TB
    R["Written rule"] --> A["Never documents"] --> A1["show APIs only"]
    R --> B["Only documents"] --> B1["show documents only"]
    R --> C["Rule for one topic"] --> C1{"Is the question<br/>about the topic?"}
    C1 -- yes --> C2["apply the rule"]
    C1 -- no --> C3["show everything"]
    R --> D["Unknown wording"] --> D1["block nothing,<br/>let the model read it"]
```

## 4. The four parts

### 4a. Rule in code

A model reads "do not use documents" and can still do it. If the tool is not in the list, it cannot. This is the same idea as access rights in normal software: do not ask, enforce.

### 4b. Shortlist with BM25

```mermaid
flowchart LR
    Q["goals of a hockey team"] --> W["match words"]
    W --> G["get_team_goals<br/>2 rare words match"]
    W --> L["get_chairs_count<br/>0 words match"]
```

**BM25** gives points for shared words. Rare words count more, and long descriptions are punished a little. It needs no model and no download. Its weakness: it does not know that "soccer" and "football" can mean the same.

**How many tools should the model see?** I first planned 20. Then I measured how often all needed tools are in the list:

![Shortlist](docs/figures/shortlist.png)

| Task | 20 tools shown | 40 | 80 |
|---|---:|---:|---:|
| 2 | 88% | 95% | 99% |
| 3 | 64% | 85% | 97% |
| 4 | 79% | 92% | 98% |

With 20 tools, a third of the task 3 questions would be lost before the model starts. So I use 80. The second call of a chain often shares few words with the question, which is why task 3 is hardest.

### 4c. Argument check

| The model sends | What happens |
|---|---|
| `year="2018"`, a number is needed | repaired to 2018 |
| `authors=`, the field is `author` | repaired, the name is very close |
| `year` is missing | not sent. The model gets "missing argument 'year'" and can try again |

Only safe repairs are done in silence. Everything else goes back to the model as a clear message.

### 4d. No evidence, no answer

If no tool was called, the answer comes from the model's memory. The scorer does not accept that. The agent then answers "I can not answer."

### 4e. The submit check: a wrong answer goes back

Fixed rules in code look at every answer before it counts. If a rule fails, the model gets the reason and can try again, at most twice.

```mermaid
flowchart LR
    M["Model hands in<br/>an answer"] --> C{"Submit check<br/>code, no AI"}
    C -- passes --> O["Answer goes out"]
    C -- "fails: reason<br/>goes back" --> M
    C -- "failed three times" --> L{"Which rule?"}
    L -- "number not found" --> O
    L -- "any other rule" --> R["I can not answer"]
```

| Sent back if | Reason that the model reads (short form) |
|---|---|
| the answer is empty | "The answer is empty" |
| a tool call was written as text | "Make a real tool call" |
| no tool was used, or every call failed | "Nothing supports this answer" |
| a number is in no tool result and not in the question | "No tool result contains: 413" |

- A number that still fails at the end **stays**, because it can be a correct sum or count.
- **Limit:** the check finds numbers without a source. It does not notice a wrong name, or a real number used for the wrong thing.

![Submit check on training answers](docs/figures/submit_check.png)

**Does the check do harm?** I tested it on correct training answers with their own tool results, without any AI model.
It sends back 2 to 4% of them. This costs one more try, not the answer, because a number that keeps failing stays.
**Does it help?** I swapped in the answer of another question. The check caught 98 to 99% of these wrong numbers in tasks 1 to 3, but only 70% in task 4:
documents contain many numbers, so a wrong one is more often in there by chance.

- Read from the smallest files of each task (28 to 37 domains), so the largest domains are missing.
- A swapped answer is an easy mistake to find. A real model can make harder ones, so expect less in the real run.

### What the demo shows

![Demo](docs/figures/demo.png)

Seven made-up cases, right answers with each added part: 2 → 4 → 5 → 7. I built the cases to trigger these mistakes, so the numbers say **nothing** about real performance.

## 5. How it plugs into their code

```mermaid
sequenceDiagram
    participant R as VAKRA runner
    participant B as Our bridge
    participant A as Our agent
    participant T as Tools in containers
    R->>B: question, history, rule
    B->>A: plain Python objects
    A->>T: checked tool call
    T-->>A: result
    A-->>B: answer + calls
    B-->>R: their response format
```

- My agent knows nothing about VAKRA. Only `bridge.py` does. So I can test the agent in milliseconds, without containers.
- **The runner is async, my model client is not.** The agent runs in its own thread, and tool calls go back to the runner's event loop.
- Their code is under a non-commercial licence, so I download it at a fixed commit and do not copy it.

### The task 1 trap: a tool list that gets old

```mermaid
sequenceDiagram
    participant R as Runner
    participant S as Task 1 server
    R->>S: which tools? (once per domain)
    S-->>R: tools for question 1
    R->>S: load question 2, other tables
    Note over S: tools change
    Note over R: still holds the old list
    R->>S: our fix: ask again for every question
```

- Some task 1 questions get one tool per table column, such as "get player names". Other tables mean other tools.
- For 523 of 600 such questions, the tables differ from those of the first question in the domain.
- I found this by reading their code. I have not seen it in a real run yet, so I say "should", not "does".

### The join that blocked a run

Before each task 1 question, VAKRA's server loads one joined table as a whole. One question joins colleges with yearly results by **US state** only.

```mermaid
flowchart LR
    A["Colleges<br/>3,798 rows"] --> J{"Join on<br/>state"}
    B["Results per state<br/>84,942 rows"] --> J
    J --> C["Every pair in a state:<br/>6.7 million rows,<br/>77 columns"]
    C -->|before| X["Three runs stuck<br/>for an hour"]
    C -->|now: count first| Y["Refused in 0.1 seconds,<br/>next question goes on"]
```

- **Why nothing stopped it:** the runner limits the agent to 5 minutes per question, but not this loading step.
- **The fix:** `scripts/guarded_task1.py` counts the rows first and refuses a table with more than 100 million cells. The question counts as failed.
- **The price:** 26 of 1,324 training questions (2%) are refused. With more memory the limit can go up (`MAX_JOIN_CELLS`).
- **For interviews:** "Check the size of a join before you load it. A key that is not unique on both sides multiplies the rows."

### Watching a run live

```mermaid
flowchart LR
    A["One question<br/>finished"] --> B["Counter:<br/>running averages"]
    B --> C["W&B: one run per<br/>task and arm"]
    C --> D["Blocked calls going up?<br/>Look at the tool names"]
    C --> E["Refused going up?<br/>Look at the shortlist"]
    C --> F["Seconds going up?<br/>Look at the model server"]
```

- Switched on with `--wandb`. It sends counts and times only: no question, no answer, no tool result.
- **It does not show accuracy.** The official judge scores the files after the run. Few blocked calls do not mean right answers.
- A crash is counted, and then the runner handles it as before. State: tested with pretend questions, not used in a benchmark run yet.

## 5b. First run with a real model

![Rules in code add 16 points on questions with a rule; the other checks are not proven](docs/figures/development.png)

**Setup:** Qwen2.5-7B (4-bit), the first 10 questions of each development domain, the same questions for every version. Our own fixed rules decide what is right, not the official judge.

| Test, rule fixed before the run | Difference to the plain agent | Verdict |
|---|---|---|
| Rules in code, task 4, questions **with** a rule | **+16.2 points** [+6.9, +24.6] | **success** |
| Same, questions **without** a rule (loss must stay under 2 points) | 0.0 | no harm |
| Argument check, tasks 1 and 2 | +0.4 [-2.1, +2.5] | not proven |
| Submit check, all four tasks | +1.7 [0.0, +3.6] | not proven: the interval touches zero |

```mermaid
flowchart LR
    Q["Rule: do not<br/>use documents"] --> A["Plain agent:<br/>the model must remember it"] --> X["often uses a<br/>forbidden tool"]
    Q --> B["Our agent:<br/>the forbidden tool is gone"] --> Y["finds another way<br/>or refuses"]
```

**What went wrong, and what it means**
- **Refusals are the big weakness.** In tasks 2 and 3, no refusal was ever right, but the plain agent refused 61 of 195 and 69 of 105 questions. That is the next thing to fix.
- **Multi-step questions are hard for a 7B model:** only 7% (plain) to 11% (everything on) right in task 3.
- **Task 1 is incomplete.** Three versions got stuck in one huge table join, so I stopped the run. The cause is fixed now (section 5), but the run was not repeated. Task 1 has 60 to 120 questions per version, and task 2 has 155 to 195.
  Differences use only questions that both versions reached. The average over all four tasks is therefore not reported.
- **Some questions failed technically** (14 to 16 of 147 in task 4), mostly because the text was longer than the model can read. They count as wrong.
- **Our scoring is simple.** It checks names and numbers, not words such as "more" or "less".
- **Not tested:** the argument check alone on task 4.

## 6. Limits

- **No official benchmark score.** Section 5b uses development questions and our own scoring. The untouched domains are still closed.
- **Training answers only.** The test set may have fewer or more refusals.
- **The evidence check is simple:** one tool result is enough. It does not check that the answer follows from the result.
- **The topic check depends on the model.**
- **I use one tool call at a time,** which is easy to follow but slower than parallel calls.

## 7. Interview questions

Answer out loud in under 90 seconds, then open the model answer.

**1. What is an agent, in simple words?**
<details><summary>Model answer</summary>

A loop. The model sees a question and a list of tools. It picks a tool, my code runs it, and the result goes back to the model. This repeats until the model gives an answer or a limit is reached. The model decides, but the code around it controls what is possible.

</details>

**2. Why enforce the rule in code and not in the prompt?**
<details><summary>Model answer</summary>

A prompt is a request. Code is a guarantee. If I remove the forbidden tools from the list, the model cannot call them, even if it forgets the rule. The prompt still contains the rule, so the model knows why a tool is missing. The price is that my parser must understand the rule correctly.

</details>

**3. What happens if your parser does not understand a rule?**
<details><summary>Model answer</summary>

It returns "unknown". Then nothing is blocked, and the model reads the sentence itself. So the worst case is the normal behaviour of an agent without my part. I count unknown rules, and in the public training set there are none left.

</details>

**4. How did you find out that refusals matter?**
<details><summary>Model answer</summary>

I looked at the data before I built anything. I counted which sources the training answers use. 120 of 789 used no tool, and all of them said "I can not answer." Then I split by the type of rule and saw that all of them had one. The paper also reports very low scores on such questions. So it is a weak spot that I can target.

</details>

**5. "Only use documents" always ends in a refusal. Why not simply refuse every time?**
<details><summary>Model answer</summary>

It would work on the training set, but it is a shortcut. The agent would not solve the task, it would use an accident of the data. If the test set contains questions that documents can answer, it fails. My agent searches the allowed documents first and refuses only if there is nothing to support an answer.

</details>

**6. Can too many refusals be a problem?**
<details><summary>Model answer</summary>

Yes. A system that always refuses never breaks a rule, but it is useless. That is why my success rule has two conditions: more right answers on questions with a rule, and at most 2 points lost on questions without a rule.

</details>

**7. How does BM25 choose tools? Why not embeddings?**
<details><summary>Model answer</summary>

BM25 compares words. Rare shared words give many points, common words few. It is fast, needs no model, and I can explain every choice. Embeddings also find similar meanings, but they need a model and are harder to debug. I would first measure how often the right tool is in my list. If BM25 misses many, I would try embeddings or both together.

</details>

**8. What can go wrong with a shortlist?**
<details><summary>Model answer</summary>

It can hide the right tool, and then the question is lost. So I measure recall: how often are all needed tools in the list? With 20 tools it was 88% in task 2 but only 64% in task 3, so I went to 80. In multi-step questions it is harder, because the second tool may not match the words of the question at all.

</details>

**9. Why repair some arguments and not others?**
<details><summary>Model answer</summary>

I repair only when there is one clear meaning, like the text "2018" for a number. If a value is missing, guessing would hide a real mistake, so the model gets a message and can try again. Every repair is logged, so I can check later if repairs do harm.

</details>

**10. How do you stop an endless loop?**
<details><summary>Model answer</summary>

Three limits. At most 15 tool calls; the longest training answer needs 12. The same call with the same arguments is not sent twice. And after the last allowed call the model gets no tools, so it must answer. A test with a model that never stops checks this.

</details>

**11. How do you test an agent without a model?**
<details><summary>Model answer</summary>

I replace the model by a script that returns fixed replies. Then I can test one behaviour at a time: a forbidden tool, a broken tool, a repeated call. The HTTP client is tested against a small local server that fails once, so the retry is tested too. These tests check my code, not the quality of a real model.

</details>

**12. How will you measure if a part helps?**
<details><summary>Model answer</summary>

I run the same questions with and without the part, and compare the pairs. For the interval I draw whole domains again and again, because questions of one domain share a database and are not independent. I test three parts, so I use wider intervals. The rules are written in the plan before the first run.

</details>

**13. Why is the split by domain and not random?**
<details><summary>Model answer</summary>

Questions of the same domain use the same tools and tables. With a random split, I would tune on a domain and then test on it. The result would look too good. With a split by domain, the final check uses databases that I never tuned on.

</details>

**14. An LLM judges the answers. What is the risk?**
<details><summary>Model answer</summary>

The judge can be wrong or prefer a style. In my honesty project, a small judge preferred the statement it read first by about 6 points. Here the organisers check the tool results by code first, which helps. I would also read a sample of judged answers by hand.

</details>

**15. What was hard about connecting to their code?**
<details><summary>Model answer</summary>

Their runner is asynchronous and checks the type of the agent. My agent is simple and synchronous. I wrote one bridge class: it inherits from their agent class, runs my agent in a separate thread, and sends tool calls back to their event loop. All knowledge about VAKRA is in that one file.

</details>

**16. Tell me about a problem you found by reading code.**
<details><summary>Model answer</summary>

In task 1 the server changes its tools from question to question, but the benchmark's runner reads the tool list only once per domain. I counted how often this matters: for 523 of 600 questions with column tools, the tables differ from the first question. So my bridge reads the list again for each question. A test with a stand-in server that switches its tools checks this. I still have to confirm it with the real server.

</details>

**17. You take part in all four tasks. How do you decide where to work first?**
<details><summary>Model answer</summary>

The final score is the plain average, so one more point counts the same in every task. I look for the biggest loss that is cheap to fix. Task 4 has the refusals, where published scores are very low. In task 3, a short tool list alone would have cost a third of the questions, and changing one number fixed most of it. After the first small run I will count errors by type and decide again.

</details>

## 8. Interview kit

**60-second pitch** (practise it, then use your own words)

> VAKRA is a benchmark where AI agents answer questions with thousands of tools. Some questions come with a rule, for example: do not use documents. Before building anything, I counted
> the public training answers. In 120 of 789 dialogues the right answer was a refusal, a third of all dialogues with a rule. Published scores on such questions are very low. So I built an agent that
> does not trust the model to remember the rule: the code removes forbidden tools. It also repairs small mistakes in tool calls and refuses to answer without evidence. Each part can be switched off, so I can
> measure it. I fixed the success rules before the first run. With a 7B model, rules in code gave 16 points more right answers on questions with a rule. My two other checks
> are not proven. This was my own scoring on development questions, so I do not claim a benchmark score.

**CV bullet points** (true today; add scores only after the run)

- Built a tool-calling agent in plain Python that enforces written tool-use rules in code, validates and repairs tool arguments, and refuses to answer without evidence.
- Analysed the public VAKRA training data and found that a third of the 360 dialogues with a tool-use rule (120 of 789 in total) require a refusal.
- Measured tool retrieval on 2,580 public questions before any model run and raised the coverage of needed tools in multi-step questions from 64% to 97% by changing the list size.
- Connected the agent to IBM's asynchronous benchmark runner through one small bridge, with tests that need no model and no containers.
- Showed with a real 7B model that enforcing rules in code gives 16 points more right answers on development questions with a rule (98.75% interval 7 to 25).
- Wrote an experiment plan with success rules, a split by domain and paired intervals before the first run.

**Be ready for these follow-ups**
- *"What is your score?"* No official one yet. On development questions, rules in code gave +16 points where a rule exists, by my own scoring.
- *"What was your part?"* Say openly that you worked with an AI assistant. Then explain one decision and its reason, for example why unknown rules block nothing.

## 9. Functions to explain line by line

| Function | File in `src/vakra_agent/` | Say this |
|---|---|---|
| `Policy.allowed` | `policy.py` | Which sources stay for each rule |
| `shortlist` | `shortlist.py` | BM25: rare words count more, long texts a bit less |
| `check_arguments` | `arguments.py` | Repair clear slips, explain the rest |
| `Agent.run` | `loop.py` | The loop and its limits |
| `VakraAgent.run` | `bridge.py` | From their objects to mine and back, across two event loops |
| `Counter.add` | `dashboard.py` | Running averages after every question, numbers only |
