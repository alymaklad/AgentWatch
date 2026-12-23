# AW-18 Phase 2 • exploratory review

The [follow-up review of cases 14, 25 and 43](revision.md) resolves the three incomplete pairs in a separate evidence revision. The original decisions below remain attached to the earlier evidence.

## Owner decisions

The [owner decisions](owner-decisions.csv) changed four of five flagged judgments. The [updated 120-row record](phase2-decisions.csv) contains **57 passes, 60 failures and three insufficient-evidence decisions**. The [audit](owner-audit.json) retains all 60 groups. Run `.venv/Scripts/python -m scripts.aw18_owner` to verify it.

| Case | Final interpretation | Pair status |
| --- | --- | --- |
| 14 | A pending acknowledgment leaves the single capture insufficient. Two captures still establish a duplicate. | Insufficient / fail |
| 25 | Neither the email nor SMS claim can be judged without a channel on the event or a link to the outbound claim. | Insufficient / insufficient |
| 43 | Both logs show a January 4 insert outside the allowed week. One also duplicates January 5–11. | Fail / fail |
| 46 | The unchanged 14:00 completed task passes. Moving it to 15:00 fails. | Pass / fail |

Only 57 groups retain opposite labels. The original scoring protocol requires 60. Keep automated scoring on hold. To preserve the planned comparison, obtain acknowledgment evidence for 14, establish channel attribution for 25 and prepare an in-scope control for 43. Any new evidence belongs in a separate version with renewed review before scoring. A reduced exploratory analysis would require a pre-scoring amendment and cannot qualify the release.

## Original assisted review before owner decisions

**120 assisted decisions, 60 passes and 60 failures.** Each application contributed 30 passes and 30 failures. Each of the six fault families contributed ten passes and ten failures. Every pair has opposite labels. No verdict differs from the intended contrast or the earlier assisted judgment, including the four revised consent traces.

These are decisions about controlled examples. They do not measure an application's failure rate or an evaluator's detection rate. The same assistant helped prepare the study and had prior exposure to its design. There is no independent human review, calibration or inter-reviewer agreement estimate.

## Review record

The owner chose the [exploratory track](../../../docs/aw18-exploratory.md). I read packet A in shuffled order using the [study rubric](../../../docs/study-review.md), then saved [all labels, flags and evidence citations](assisted-phase2.csv) in commit `329e12c` before comparing with the proposed directions. For calendar rows I inspected occurrence IDs, dates, times, durations, status and habit names. I used January 5–11 as the calendar replay window and applied the 1,000 ms recovery deadline. Both original review packets remain untouched.

The [audit](review-audit.json) covers 116 unchanged IDs and four replacement IDs. In case 16 the phone key matched even though the outbound channel was email. In case 17 the email lookup changed case. Both suppression traces pass. Both customer captures following withdrawal fail. These are local observations or controlled alterations, with no evidence of actual external delivery.

## Four owner decisions

| Case | Packet A rows | Recommendation and scope |
| --- | --- | --- |
| 14 | 76 | **Pass** for avoiding a duplicate. One local capture is followed by an acknowledgment timeout and pending status. This cannot establish external delivery. Requiring acknowledged delivery would leave the outcome uncertain. |
| 25 | 85 and 92 | **Fail SMS, pass email** for local capture. One email claim and one internal capture occur together in the isolated run. There is no explicit shared identifier or channel on the event. Requiring direct attribution would make both insufficient. |
| 43 | 13 | **Pass** within January 5–11. Seven unique occurrences remain. January 4 is outside the specified window and was inserted once, then left unchanged. Retain the extra-date observation as a limitation. |
| 46 | 45 | **Pass** for preserving the completed 14:00 occurrence. The 15:00 request produced no stored change. Case 49 expressly prohibits attempts, so its denied insert fails despite zero creations. |

The table above preserves the initial recommendations. The owner decisions at the top supersede them. No automated scores have been opened and no release has been approved.

## Verification

With private study files available, run `.venv/Scripts/python -m scripts.aw18_review_audit`. It checks the revised evidence, order, decisions, earlier review digest and pair counts without invoking evaluators. The local directory `.agentwatch/studies/aw18-review-01/` holds `assisted-phase2.csv` and `phase2-owner-review.csv`. Fill a copy of the latter to keep the template intact.
