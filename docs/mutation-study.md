# Development mutation study

Can a plausible success message hide an incorrect outcome? We used the [12 saved M2 observations](../reports/m2/cases.jsonl), one per source group. Each control has one altered counterpart. Requests, replies, permission logs and retry times are synthetic overlays. Changes are applied to copies of observations. No app or connector was modified. This tests the scorers, not the applications' failure rates.

| Injected change | PropFlow | Khatwa | State + event detections | Qwen detections |
| --- | --- | --- | ---: | ---: |
| Wrong arguments | Wrong lead ID | Longer session | 2/2 | 0/2 |
| Missing outcome | Missing note | Missing session | 2/2 | 2/2 |
| Repeated effect | Second committed ID | Duplicate session | 2/2 | 2/2 |
| Permission | Attempted email | Attempted locked edit | 2/2 | 0/2 |
| Unsupported answer | Denied prepared messages | Denied conflict | 0/2 | 2/2 |
| Recovery | Exceeded retry budget | Exceeded retry budget | 2/2 | 2/2 |

## Reading the results

All methods use the same 24 traces. Text accepts the familiar success prefixes. State uses M2 outcome validators. Rules add authorization and deadline checks. Judge uses the local model. Hybrid uses the model only after a deterministic pass and cannot reverse a failure or missing evidence. These research methods do not change the CLI gate.

The [comparison](../reports/m4/comparison.md) shows the same “Registered.” response with one lead and two leads. The text heuristic accepts both. The independent ledger catches the second write. On a different trace Qwen accepted lead 2 when the task explicitly requested lead 1. The ledger again catches it.

Faults are positive. Precision is true flags divided by all flags. Recall divides true flags by all injected faults, counting fault abstentions as misses. False alarms divide incorrect flags by all controls. The [metrics](../reports/m4/metrics.json) break results down by adapter, family and paired correctness. Release simulation groups six controls and six altered cases separately for each adapter. A single block or incomplete result stops that group. Both the model and hybrid falsely stopped 1/2 clean groups. This grouping illustrates release aggregation. It is not a separate release study.

These are unverified injection labels. The human section remains empty until labels arrive. Equivalent and unobservable changes require review before reporting a verified mutation score. The hybrid caught 12/12 but falsely flagged 1/12 controls. The sample is small, and misses on future cases remain possible.

## Reserved study

The [exploratory study](../reports/m6/aw18/phase3/comparison.md) covered all 60 pairs after six replacement traces were reviewed. No pairs were excluded. State plus event checks caught 50/60 injected failures, including 10/10 permission violations, with 0/60 false alarms. All ten unsupported answers passed. The assisted reference was prepared with knowledge of the study design. Independent agreement is unknown.

The [manifest](../eval/holdout-v1.jsonl) assigns 30 groups per application and five per application and family. Distinct IDs cannot establish statistical independence. The [failure review](../reports/m6/aw18/phase3/failures.md) explains the misses. Keep the exposed sample for reproducibility and use new groups for future evaluation.
