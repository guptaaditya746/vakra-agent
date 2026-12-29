# Tool selection under constraints

**Does refreshing the shortlist recover tools during multi-hop reasoning?**

Proposed follow-up. Execution is pending. [Existing project](../README.md) · [Ideas and prior decisions](../docs/ideas-log.md) · [Learning notes](../NOTES.md)

## Reading and reproduction

Tool policy and information retrieval interact. Coverage of the shortlist is only one part of successful execution. [Read the reference](https://arxiv.org/abs/2608.12282)

Start with [the existing project entry point](../scripts/run_vakra.py). Match its split, preprocessing, scorer and compute budget before changing one factor. Record the upstream revision, dataset version, reported value, reproduced value and difference. If the population or metric differs, report the two estimates separately.

## Comparison

| Choice | Proposed design |
| --- | --- |
| Reference | static shortlist of 80 |
| Candidate | refreshed shortlist |
| Outcome | task accuracy (higher is better) |
| Independent unit | domain |
| Development grid | refresh interval in calls · 1, 2, 4 |

Use development domains for tuning. Enforce the same tool rules and total token budget on both arms. Reject policy regressions.

**Source fields.** domain, task, question ID, tool coverage, call count, policy verdict and accuracy. Keep raw data in its authorised environment. Export only paired aggregate scores. Check missingness, duplicate IDs, group sizes, outliers, failed runs and split overlap before fitting. Keep the same cases across settings.

## Interview questions

**How is the endpoint calculated?** Average correct final decisions within each domain. Report required refusals and forbidden calls separately.

**What could produce a misleading win?** A correct refusal and a failed search can look identical. Inspect the permitted tool paths and judge availability.

**Why compare in pairs?** For matched scores A and B, Var(B − A) = Var(A) + Var(B) − 2 Cov(A,B). Shared difficulty can reduce the variance of the difference. Equal group weights answer a different question from pooling all cases.

## Next decision

Check the original study criteria first. Freeze the setting on development scores. Inspect the held-out effect, its interval and the failure cases before accepting a change. Treat this replay as exploratory wherever the project specifies a different scorer, weighting or multiple-testing rule.

[Remote workflow](REMOTE.md) · [Machine-readable grid](study.json) · [Paper draft](manuscript.md)
