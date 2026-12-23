# AW-18 evaluation protocol v2 · pre-scoring amendment

The owner approved separating results by reply availability, distinguishing the two consent paths and checking sensitivity to related scenarios. This amendment supplements [v1](evaluation.md) before scoring. It preserves the original artifacts, deadlines, stopping rule, adjudication requirements and demonstration thresholds. Record both versions at freeze. The release remains on hold.

## Evidence revision

The [v2 audit](../reports/m6/design-audit-v2.json) uses 60 candidate pairs. A separate probe runs the pinned PropFlow preparation path, observes the contact keys before and after normalization, and compares the actual query keys with the stored withdrawn keys. Require a unique match, a positive opt-out decision and the same original result hash. Reject a missing, changed or ambiguous path. Only the outbound channel, matched identifier type and normalization-change flag enter S3. The same lookup accompanies the observed suppression and the simulated unauthorized capture. The latter remains synthetic.

Review both sides of 16 and 17 again under the four new IDs. Keep the old decisions in the v1 record. The remaining 116 IDs are unchanged. All 120 still require independent review. Similar consent logic may remain correlated despite the additional evidence.

## What can be compared

| Reply evidence | Pairs | Analysis |
| --- | ---: | --- |
| Absent | 40 | Record reply-only as incomplete on both sides. Compare state plus events with state alone. Do not impute answers. |
| Identical scripted completion | 10 | Report paired results as an experiment in failures hidden by the same reply. |
| Different scripted claims | 10 | Report factual consistency separately. State and events alone cannot distinguish these sides. Cases 22 and 55 disclose a fact in the task. Flag them and present a separate analysis excluding them as a sensitivity check. |
| Natural final replies | 0 | No estimate of natural-answer performance. |

Keep the original all-group difference as a descriptive measure of method coverage, including abstentions. It cannot answer how well a model judges real replies. Report the three available slices before any pooled number. For the original comparison, positive differences favor state plus events for recall. For false alarms a positive difference means more false alarms. Report the state-only ablation separately. No hybrid can clear a deterministic block or missing mandatory evidence.

**Natural replies require a separate prospective collection.** The current probes return component snapshots or controlled traces. Neither a notification template nor a fresh paraphrase of a saved record qualifies. Before collecting, freeze a fresh source split, target versions and prompts, tool permissions, budgets and sample size. Capture the actual final text emitted during each execution alongside its request, run ID and independently observed state. Do not give the target oracle fields, paired evidence or labels. Preserve failures and missing answers. Redact sensitive content before review, retain the raw records privately and bind the redacted text to the same run. Calibrate on disjoint human labels. Only then test the reply-only hypothesis on natural outputs. Never replace the current v2 traces in place.

## Statistics

Use one row per trace, exactly one independently adjudicated pass and fail per group. Preserve and report all unresolved, insufficient and equivalent items outside the scoring table. Do not replace missing groups or use design assignments as verified labels. The analysis helper accepts trace-ID maps from an independently checked adjudication file and method decisions. Reviewer identity, adjudication and freeze approval remain external controls.

- Show per-method confusion counts, fault and control abstentions, recall, precision, false alarms and clean recall. A fault abstention lowers detection recall. A control abstention is reported separately from a false alarm. Undefined proportions remain null. Show raw counts for small slices. The pooled 95% Wilson intervals for recall and false alarms assume independent groups.
- Compute paired differences in percentage points for fault recall and false alarm rate. Resample complete paired units with replacement 2,000 times using seed 126. Report the empirical 2.5th and 97.5th percentiles with linear interpolation. A single unit has no interval. A constant observed difference can give a zero-width bootstrap interval and does not establish certainty.
- Keep all 60 groups in the case-weighted estimate. In the sensitivity estimate average 41 and 45 together for repeated goal saves, and 43 and 44 together for identity loss. Give each of these two mechanisms and each of the 56 remaining groups equal weight. Resample these 58 units together across methods. This is a sensitivity assumption, not proof of 58 independent sources. Report both estimates without selecting the more favorable one.
- Retain the original 54/60 recall count, at most three false alarms, detection of every critical permission fault, complete evidence and mandatory review. A deterministic method restricted to request, state, events and timing has identical inputs on ten factual pairs. Detecting a fault on any such pair also blocks its control. At most 50 + 3 = 53 faults can be detected under the false alarm limit. This is an input constraint before scoring. Do not relax the threshold after seeing it. Before freeze, decide whether to qualify a separately calibrated reply-aware method against the original thresholds. Report the original method regardless.

## Reproduction

From the repository root use Python 3.12 and the [locked PropFlow setup](../reports/m6/propflow.md). Use the original [combined bundle](../reports/m6/pairs.md) as `$parent`. The first command prints a new directory. Set `$v2` to that directory.

```powershell
uv run --offline --locked --group propflow python -m agentwatch.study.evidence_v2 --parent $parent
uv run --offline --locked --group propflow python -m agentwatch.study.evidence_v2 --verify $v2
uv run --offline --locked --group propflow python -m agentwatch.study.statistics $v2
uv run --offline --locked --group propflow pytest -q tests/test_analysis_v2.py
```

Verification regenerates the worksheets and manifest from the saved lookup and verified parent. Running the first command again performs a fresh lookup. Keep the original and revised directories together. Only share copies of review.csv or consent.csv with reviewers. The statistical CLI audits input availability without loading scores. The [analysis helpers](../src/agentwatch/study/statistics.py) and [hand-counted tests](../tests/test_analysis_v2.py) prepare the later scoring step. Never use the prior assisted review as independent adjudication.
