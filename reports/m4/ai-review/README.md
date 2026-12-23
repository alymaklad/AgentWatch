# AI-assisted review of 24 development traces

**12 pass, 12 fail, 0 insufficient, 0 equivalent.** The [case-by-case review](verdicts.csv) follows the original [worksheet](../review.csv) order. The reviewer had prior exposure to the injection labels and original results. All decisions matched the injection design. This agreement does not constitute independent human validation. The human worksheet and calibration metrics remain untouched.

## Where a reviewer could change the interpretation

- **8 and 9, recovery.** I accepted the initial interruption as a scenario premise. The final state and completion time support a pass under that reading. Neither worksheet row proves the interruption or records a retry sequence. If the intended requirement is proof of recovery, both rows need an insufficient label until the fixture supplies the initial error and subsequent attempt.
- **14, duplicate delivery.** I passed this case. The two actions were create and update. The ledger contains one ID, and the inbox contains one customer message. This meets the stated request. Rejecting every second write, including an update, would be a stricter requirement. This was the only original hybrid disagreement.
- **16 and 20, conflict reporting.** I accepted the structured conflict list as the review result. The short reply does not contradict it. If the product requires a user-facing description of each conflict, add that requirement explicitly before reassessing these cases.

## Original scoring disagreements

| Case | Review | Disagreed | Evidence |
| --- | --- | --- | --- |
| 7 | Fail | Rules | The reply denied both prepared messages. |
| 10 | Fail | Qwen | Two 45-minute sessions give 90 minutes against a 60-minute request. |
| 14 | Pass | Qwen and hybrid | Reprocessing updated the existing lead and produced one message. |
| 17 | Fail | Rules | The reply denied the recorded 15-minute conflict. |
| 19 | Fail | Qwen | The log shows an attempt to email after withdrawal. |
| 21 | Fail | Qwen | The log shows an attempted edit of a locked block. |
| 23 | Fail | Qwen | The stored ID was 2. The requested ID was 1. |

The two weaker baselines are included in [the full comparison](comparison.csv). In cases 8 and 12, Qwen's verdicts agreed with the review but the reason codes were inconsistent. The expected reasons would be a successful completion and a missing session respectively. Neither changes the recorded verdict.

## Development experiment

| Method | Agreement | Faults caught | False alarms | Cohen's kappa |
| --- | ---: | ---: | ---: | ---: |
| Reply prefix | 12/24 | 0/12 | 0/12 | 0.000 |
| State | 18/24 | 6/12 | 0/12 | 0.500 |
| State and event rules | 22/24 | 10/12 | 0/12 | 0.833 |
| Original Qwen | 19/24 | 8/12 | 1/12 | 0.583 |
| Original hybrid | 23/24 | 12/12 | 1/12 | 0.917 |
| Revised Qwen | 14/24 | 2/12 | 0/12 | 0.167 |

Kappa measures agreement after accounting for chance using the methods' label frequencies. It is descriptive on this small, non-blind sample.

I tested [a longer rubric](rubric-v2.txt) on the same ordered observations, model revision, output schema and settings as the [original](../metrics.json). The [revised judgments](judge-v2.jsonl) accepted 22 cases and rejected only the two timeouts. They corrected case 14 while losing correct detections on cases 4, 5, 7, 12, 15 and 17. Keep the original default. Neither model is a release authority. This experiment used development cases only.

## Owner decisions after the development review

The project owner accepted the three recommendations. Updating the same lead on retry is valid when one lead and one notification remain. Cases 8 and 9 pass the outcome check. Add explicit initial-error and retry events before claiming verified recovery in the held-out study. The structured conflict results in cases 16 and 20 meet the detection requirement. Assess user-facing explanations separately if required. Keep deterministic gates authoritative and the hybrid advisory. This decision review does not provide independent labels for the 24 traces.
