<h1 align="center">VAKRA Agent</h1>

[Research guide](research/README.md) · [Paper draft](research/manuscript.md) · [Remote runs](research/REMOTE.md)

<p align="center"><i>Can a tool-using AI agent follow written rules, and say "I can not answer" when the rules leave it no way?</i></p>

<p align="center"><img alt="SemEval 2027: Task 11" src="https://img.shields.io/badge/SemEval%202027-Task%2011-4c6ef5"> <img alt="status: development run done, no official score" src="https://img.shields.io/badge/status-development%20run%20done,%20no%20official%20score-orange"> <img alt="python: 3.11+" src="https://img.shields.io/badge/python-3.11+-3776ab"></p>

<p align="center"><img src="docs/figures/train_rules.png" alt="With the rule only use documents, the right answer is a refusal in 58 of 58 training questions" width="95%"></p>

**TL;DR.** [VAKRA](https://github.com/IBM/vakra) tests agents on thousands of tools, and some questions come with a rule such as "do not use documents".
We counted the public training answers: in **120 of 789** dialogues, the right answer is exactly *"I can not answer."*, and all 120 have a tool rule. That is a third of the 360 dialogues with a rule.
So this agent does not hope that the model remembers the rule. **It enforces the rule in code.** With a real 7B model this gave **16 points more right answers** on development questions with a rule. **There is no official benchmark score yet.**

**Preparing for an interview?** Read [NOTES.md](NOTES.md): every idea with a picture, and questions with answers.

## How it works

```mermaid
flowchart LR
    Q["Question<br/>+ rule"] --> P["1 Rule in code<br/>remove forbidden tools"]
    P --> S["2 Shortlist<br/>show the best 80 tools"]
    S --> M["Model<br/>picks one tool"]
    M --> A["3 Argument check<br/>repair or explain"]
    A --> T["Tool"]
    T --> M
    M --> E["4 Evidence check<br/>no tool result,<br/>no answer"]
    E --> R["Answer or<br/>I can not answer."]
```

| Part | The problem it targets |
|---|---|
| **1 Rule in code** | On questions that cannot be answered under the rule, published scores go [as low as 2.4%](https://arxiv.org/abs/2608.12282) |
| **2 Shortlist** | Task 2 offers [more than 150 tools](https://www.aclweb.org/portal/content/call-participation-semeval-2027-task-11-vakra-advanced-evaluating-multi-hop-multi-source) at once |
| **3 Argument check** | The authors report many [wrong argument names and values](https://huggingface.co/blog/ibm-research/vakra-benchmark-analysis) |
| **4 Evidence check** | Some models [answered from memory](https://huggingface.co/blog/ibm-research/vakra-benchmark-analysis) and skipped the tool |

Each part can be switched off, so its effect can be measured alone. The first run with a real model:

![Rules in code add 16 points on questions with a rule; the other checks are not proven](docs/figures/development.png)

**Rules in code passed** the success rule we fixed before the run. **The argument check and the submit check are not proven.** Scored by our own fixed rules on development questions,
not by the official judge. What failed, and which questions are missing, is in [NOTES.md, section 5b](NOTES.md#5b-first-run-with-a-real-model).

## Ready for all four tasks

We take part in **all four tasks**. The final score is their plain average, so each one counts for a quarter.

| Task | What is hard | What the agent does | Checked so far |
|---|---|---|---|
| **1 API chaining** | 2 to 12 calls in a row; the tools can change with the question | Reads the tool list again for every question, passes on the name of each new table | Tool switch tested inside VAKRA's runner, with a stand-in server |
| **2 Tool selection** | Up to 283 tools in one domain | Shows the best 80 | Right tool in the list: 99% |
| **3 Multi-hop** | The result of one call feeds the next | One call at a time, arguments checked | All needed tools in the list: 97% |
| **4 Multi-hop, multi-source** | Tools, documents and a written rule | Rule in code, evidence check | Every rule in the 789 training dialogues is understood |

**Two problems we found before any run:**

- **A list of 20 tools was too short.** We first planned to show 20 tools. That hides a needed tool in a third of the task 3 questions, so we now show 80.
- **A tool list can be out of date in task 1.** VAKRA's runner reads the list once per domain. For 523 of 600 questions with column tools, the tables differ from those of the first question,
  so the tools should differ too. We found this by reading the code and counting; we have not seen it in a real run.

<p align="center"><img src="docs/figures/shortlist.png" alt="Share of questions with every needed tool in the list, for list sizes from 5 to 80" width="85%"></p>

| Task | 20 tools shown | 40 | 80 |
|---|---:|---:|---:|
| 2 | 88% | 95% | 99% |
| 3 | 64% | 85% | 97% |
| 4 | 79% | 92% | 98% |

## See it on one example

**Made up for this page.** A library assistant gets this question and this rule:

> *When does the rare books room open?*
> Rule: *Do not use document retrievers to answer questions. Use other types of tools.*

| | Agent without rule in code | This agent |
|---|---|---|
| Tools the model sees | 10, also the forbidden document search | 9, the document search is gone |
| What happens | It searches the documents and finds 11:00 | No other tool knows the opening time |
| Answer | *The rare books room opens at 11:00.* | *I can not answer.* |
| Under the rule | **Wrong**, although the time is correct | **Right** |

Seven such cases, four versions of the agent, and a pretend model that makes typical mistakes on purpose:

<p align="center"><img src="docs/figures/demo.png" alt="Which part of the agent fixes which made-up case" width="90%"></p>

This shows what each part does. It does **not** show how good a real agent is.

## Quick start

```bash
pip install -e ".[dev]"
python scripts/demo.py                                      # the seven cases, one second, no AI model
ruff check . && pytest -q                                   # 73 tests; 1 needs a VAKRA checkout and is skipped
bash scripts/get_vakra.sh ../work questions                 # VAKRA at a fixed commit, outside this repo
python scripts/profile_train.py --data ../work/train        # rebuild the counts in the first chart
```

The main run, step by step, with its success rules: [docs/PLAN.md](docs/PLAN.md). Add `--wandb` to watch it live on Weights & Biases
(`pip install -e ".[track]"`). It sends counts and times only, never a question or an answer.

## Limits

- **No benchmark result.** Nothing here shows that the agent is better than VAKRA's own agent.
- **The first chart shows training answers.** The test set may have another mix.
- **Refusing is easy to overdo.** An agent that refuses too early loses questions it could answer. The plan measures this.
- **The list size was chosen on all public training questions.** The plan checks it again on domains that were not used for choosing.
- **The topic check needs a model,** and the model can be wrong.

Sources and licences: [NOTICE.md](NOTICE.md). Independent student project, not connected to IBM.
