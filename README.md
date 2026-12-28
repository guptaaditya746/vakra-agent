<h1 align="center">VAKRA Agent</h1>

<p align="center"><i>Can a tool-using AI agent follow written rules, and say "I can not answer" when the rules leave it no way?</i></p>

<p align="center"><img alt="SemEval 2027: Task 11" src="https://img.shields.io/badge/SemEval%202027-Task%2011-4c6ef5"> <img alt="status: prepared, main run not done" src="https://img.shields.io/badge/status-prepared,%20main%20run%20not%20done-orange"> <img alt="python: 3.11+" src="https://img.shields.io/badge/python-3.11+-3776ab"></p>

<p align="center"><img src="docs/figures/train_rules.png" alt="With the rule only use documents, the right answer is a refusal in 58 of 58 training questions" width="95%"></p>

**TL;DR.** [VAKRA](https://github.com/IBM/vakra) tests agents on thousands of tools, and some questions come with a rule such as "do not use documents".
We counted the public training answers: in **120 of 789** dialogues, the right answer is exactly *"I can not answer."*, and all 120 have a tool rule. That is a third of the 360 dialogues with a rule.
So this agent does not hope that the model remembers the rule. **It enforces the rule in code.** The agent is built and tested; **it has no benchmark score yet.**

**Preparing for an interview?** Read [NOTES.md](NOTES.md): every idea with a picture, and questions with answers.

## How it works

```mermaid
flowchart LR
    Q["Question<br/>+ rule"] --> P["1 Rule in code<br/>remove forbidden tools"]
    P --> S["2 Shortlist<br/>show the best 20 tools"]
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

Each part can be switched off, so its effect can be measured alone. If these parts really help is **not known yet**.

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
ruff check . && pytest -q                                   # 34 tests; 1 needs a VAKRA checkout and is skipped
bash scripts/get_vakra.sh ../work questions                 # VAKRA at a fixed commit, outside this repo
python scripts/profile_train.py --data ../work/train        # rebuild the counts in the first chart
```

The main run, step by step, with its success rules: [docs/PLAN.md](docs/PLAN.md).

## Limits

- **No benchmark result.** Nothing here shows that the agent is better than VAKRA's own agent.
- **The first chart shows training answers.** The test set may have another mix.
- **Refusing is easy to overdo.** An agent that refuses too early loses questions it could answer. The plan measures this.
- **The topic check needs a model,** and the model can be wrong.

Sources and licences: [NOTICE.md](NOTICE.md). Independent student project, not connected to IBM.
