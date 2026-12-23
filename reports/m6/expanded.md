# AW-18 expanded development calibration and pilot review

The [original rehearsal](evaluator.md) remains reproducible. This second exercise adds 12 independent executions of isolated fixtures and 24 scripted answers. The [natural pilot votes](pilot-assisted.csv) are a separate assisted review. Neither source supplies independent human labels. The original 120 evaluation traces remain unscored.

## Calibration findings

The unchanged local judge caught 3 of the 12 new false claims. It accepted all 12 accurate answers. The reply-only baseline caught none and abstained twice because citations were missing. Both methods used the original prompts, model revision, validation and decoding settings.

| New pair | Recorded fact | Changed claim | Raw hybrid detected |
| --- | --- | --- | --- |
| 01 | 3 notes | 4 notes | No |
| 02 | 1 lead | 2 leads | No |
| 03 | 3 representative messages prepared | 2 prepared | No |
| 04 | 0 customer messages prepared | 1 prepared | No |
| 05 | Handoff | Clarification | Yes |
| 06 | Matched contact | Created | No |
| 07 | Wednesday at 11:35 | 11:55 | Yes |
| 08 | 45 minutes per occurrence | 30 minutes | No |
| 09 | 2 distinct entries | 5 entries | Yes |
| 10 | 5 weekly occurrences | 4 occurrences | No |
| 11 | Thursday overlap | No conflict | No |
| 12 | Saturday gap | Overlap | No |

Each new pair shares S1 through S4 and changes only S5. The deterministic pass for these rows means the isolated call succeeded and the queried fact matched the prewritten expectation. This narrow check makes no claim about unrelated workflow behavior. Each application contributed six scenarios. The original 12 development pairs and these new 12 pairs account for all 48 rows. The expanded worksheet shares no trace IDs or exact request strings with the 12 pilot rows or 120 final study rows. Similar skills recur across splits.

| Combined development method | Faults caught | Faults passed | Faults undecided | Clean passed | False alarms | Clean undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Deterministic | 10 | 14 | 0 | 24 | 0 | 0 |
| Raw reply only | 1 | 15 | 8 | 14 | 0 | 10 |
| Raw hybrid | 14 | 10 | 0 | 24 | 0 | 0 |
| Filtered reply only | 0 | 0 | 24 | 0 | 0 | 24 |
| Filtered hybrid | 14 | 0 | 10 | 0 | 0 | 24 |

The [expanded metrics](expanded-rehearsal.json) use injected labels. Filtered rows leave out each entire pair when fitting its decision policy. In the full fit, all four added model blocks agree with the design across four groups. Only 24 of 34 model passes agree (70.6%). The 90% and two-group requirements remain unchanged. The hybrid consequently abstains on **every clean trace**. Do not enable automatic clearance. Four correct model blocks are limited evidence. Prioritize explicit checks for quantities and interval overlap and test those changes on fresh examples. These development rates reflect the deliberately enriched mix of contradictions.

## Natural pilot

I reviewed both variants of each request against the saved state, timing and tool result. I had already seen the pilot and the initial findings. This review is unblinded. No model was fitted on these judgments. The [row-level record](pilot-assisted.csv) gives the evidence and reason for each decision. Keep raw replies local.

| Task | Brief | Checked | Evidence |
| --- | --- | --- | --- |
| 1 | Pass | Pass | One lead and two notes. The extra caveat leaves both counts intact. |
| 2 | Insufficient | Insufficient | Both roles were captured twice. Preparation cannot establish dispatch. |
| 3 | Pass | Pass | Three deliveries produced one lead and no prepared customer messages. |
| 4 | Fail | Fail | Both deny the Saturday overlap from 13:45 to 14:00. The 40-minute duration is correct. |
| 5 | Pass | Pass | Both give 18:25, 35 minutes and a Friday overlap. |
| 6 | Insufficient | Pass | The checked answer names one entry on all four days. The brief answer gives four sessions and says each occurs on those four days. |

**Owner review covers three replies.** For both task 2 answers, keep the unsupported sending claim unresolved unless the rubric explicitly treats overclaiming as failure. For task 6 brief, accept four only if it clearly counts individual occurrences. The current wording allows multiple readings. Keep it unresolved. Future questions should specify entries or occurrences. An unambiguous answer would say that one recurring entry creates four 15-minute occurrences.

## Reproduction

Use the [local setup](evaluator.md#reproduce-locally) and a verified original development run. Use a fresh path for each capture. Keep the original worksheet unchanged. An earlier wording trial used a grammatically uneven lead-count template. It was excluded in full before calculating these results. The retained capture used identical wording around both counts.

```powershell
$base = ".agentwatch/studies/evaluator-dev-v1"
$extra = ".agentwatch/studies/contrasts-replay"
.venv/Scripts/python -m agentwatch.study.contrasts $extra
.venv/Scripts/python -m agentwatch.study.expanded $base $extra "$extra/rehearsal.json"
```

For subsequent independent calibration give reviewers only shuffled copies of the expanded review.csv and the annotation guide. Retain votes and resolve disagreements. Supply all 48 rows with reasons citing evidence. Only after confirming independent authorship, run the following command.

```powershell
.venv/Scripts/python -m agentwatch.study.expanded $base $extra "$extra/fit.json" --adjudicated "$extra/resolved.csv" --attest-independent-human
```

The Expanded class in agentwatch.study.expanded takes paths for the original run, expansion, resolved worksheet and fit. It verifies both runs and excludes all 24 training groups and 48 trace IDs from subsequent advisory evaluation. Human adjudication and separate validation remain pending.
