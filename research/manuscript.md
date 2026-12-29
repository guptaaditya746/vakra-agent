# Tool selection under constraints — working manuscript

## Abstract

Tool policy and information retrieval interact. Coverage of the shortlist is only one part of successful execution. We propose a paired study of refreshed shortlist against static shortlist of 80. The primary question is whether the change improves task accuracy on unseen groups.

## Methods

Use development domains for tuning. Enforce the same tool rules and total token budget on both arms. Reject policy regressions. The proposed search varies refresh interval in calls over 1, 2, 4. We select the best mean development gain, resolving ties by the listed order. Each domain contributes equally to the exploratory estimate.

Average correct final decisions within each domain. Report required refusals and forbidden calls separately.

## Planned results

| Comparison | Independent groups | Reference | Candidate | Signed gain | Interval |
| --- | --- | --- | --- | --- | --- |
| task accuracy | pending | pending | pending | pending | pending |

Figure 1 will show the held-out paired gain with a zero reference line. Report the study-specific checks alongside the [replay report](REMOTE.md). Keep synthetic controls separate from measured evidence.

## Limitations

A correct refusal and a failed search can look identical. Inspect the permitted tool paths and judge availability. The development search adds selection uncertainty. The group bootstrap conditions on the already selected setting. Report how many groups were available and whether confirmation used genuinely fresh data.

## Reference

[VAKRA](https://arxiv.org/abs/2608.12282)
