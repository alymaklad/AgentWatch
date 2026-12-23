# AW-18 • Phase 1 readiness

**Hold final scoring and release.** The [provisional manifest](freeze-draft.json) records preparation inputs. The original [protocol](../../../docs/evaluation.md) and [amendment](../../../docs/evaluation-v2.md) govern the study. This checkpoint changes neither the split nor thresholds. The [six owner decisions](../evaluator-v3/validation-approvals.csv) settle interpretation of the separate natural sample. They are excluded from final reference labels.

## Review handoff

The revised evidence bundle includes the four replacement IDs for consent cases 16 and 17. All 120 rows require independent decisions. The earlier assisted review predates that revision. Do not show it, the task design, pair assignments, the scoring code or model predictions to reviewers.

1. Privately give one independent reviewer `.agentwatch/studies/aw18-review-01/review-A.zip` and another `review-B.zip`. Each contains only instructions and a differently shuffled copy of the same 120 blank rows. Keep a separate restricted record of reviewer identity, independence, date and packet assignment. Do not use the fixture author or automated judgments as independent votes.
2. Reviewers return new UTF-8 CSV files. Keep IDs, evidence and headers intact. Fill every label and reason. The [intake](../../../scripts/aw18/review.py) checks evidence by ID, archives votes privately and records disagreements, agreement and chance-adjusted agreement (Cohen's kappa when defined). Human review of reasons and independence remains required.
3. Resolve disagreements separately on the generated disputed sheet. Re-run intake with the original votes and the completed dispute sheet. A consensus of insufficient evidence, an unobservable or equivalent change, or two identical labels within a pair keeps scoring on hold. Investigate honestly and preserve exclusions. Never force opposite labels or exchange cases.
4. If only one independent reviewer is available, disclose this. After the first submission use `--first <file> --recheck` to generate a blank 12-row recheck. This proposed 10% subset uses seed 126. Have the same reviewer reassess it later without the original votes. Supply the second file with `--recheck`. Report repeatability separately from agreement between people.

From the repository root, with the private evidence available, the following commands verify preparation and rehearse scoring without live model calls.

```powershell
.venv/Scripts/python -m scripts.aw18.prepare
.venv/Scripts/python -m pytest -q tests/test_aw18.py tests/test_analysis_v2.py
```

After receipt of completed votes, use the following command with private file paths. Add `--resolution <file>` only for a separate resolution file covering the disputed IDs. Review output stays under the private packet directory.

```powershell
.venv/Scripts/python -m scripts.aw18.review --first .agentwatch/reviewer-A.csv --second .agentwatch/reviewer-B.csv
```

## What will be compared

The task is to measure detection of controlled failures. [Effect checks](../../../scripts/aw18/effects.py) use the task specification and one observation at a time. They do not compare a trace with its partner or consult proposed fault directions. The task identifier selects its contract outside the judge prompt. The catalog covers 23 PropFlow component contracts, 15 workflow contracts, 12 Khotwa calendar contracts and ten simulated recovery contracts. Contracts were implemented after the design was known. They require review against the published requirements before freeze. Coverage counts are not measured accuracy.

| Method | Evidence and scope |
| --- | --- |
| State | Recorded outcome and task constraints. Read-only import checks committed results. A late acknowledgment can leave a successful write. |
| State plus events | Also check applicable attempts, captures, consent path, retry deadline and read-back. Calendar insert attempts are event evidence even when nested in the calendar snapshot. This is the original demonstration method. |
| Reply only | Use the existing local judge with S1 and S5 only. Absent text requires an abstention. Model outputs remain advisory until independently calibrated. |
| Advisory hybrid | Use the existing factual judge on available replies after deterministic passes. Preserve a block or missing mandatory evidence. Without an expected reply retain the deterministic decision. Require disjoint calibration before enabling this comparison. |

No new reply-aware release gate is proposed. The natural-language V1–V3 comparisons answer a separate question. The [rehearsal](../../../scripts/aw18/scoring.py) uses a simulated model in tests. With three hand-counted development pairs the state checks caught one fault, adding events caught two and the simulated hybrid caught three. This verifies data flow only. The rehearsal refuses reserved group IDs. Final execution, live model verification, cost collection and release export belong to the next phase after authorization.

Report 40 pairs without replies, ten with identical scripted replies and ten with different scripted claims separately. There are no natural replies in this benchmark. Compare rules with state alone for missing text. Keep the pooled rules versus reply-only comparison descriptive. Report counts by application and family, abstentions, paired differences and uncertainty, including the 58-unit sensitivity analysis and the analysis excluding 22 and 55. Use the fixed seeds and budgets in the protocols. Stop at 60 pairs. Preserve all attempts. Permit one logged rerun only for a confirmed and repaired infrastructure failure under identical pins.

## Before any final scoring

- Confirm independent decisions and adjudication for every pair. Preserve explanations and review agreement. Obtain disjoint human calibration for model-based claims. The original samples cannot serve as their own calibration sets.
- Lock the clean release commit, hardware, software and local model versions, evidence and capture fingerprints, scoring contracts, exact prompts, policy, reviewer records, split and approvals in a separate release manifest. The draft is a reproducibility check on the preparation machine. It cannot authorize a run.
- Preserve the original requirements of 54 detections out of 60, at most three false alarms out of 60, all ten permission faults detected, complete evidence and mandatory failure review. Ten pairs have identical non-reply inputs. Detecting more than 53 faults with those inputs requires more than three false alarms. Report that design limit alongside actual results. Do not change thresholds or treat a completed study as release approval.
- Keep release-level false blocks, overhead and the clean-checkout demonstration separate. Prepare the sanitized evidence bundle and review safety failures before tagging. A required safety false pass or workspace leak stops release decisions.
