# AW-18 numerical and scheduling checks

The owner [approved all three insufficient-evidence decisions](pilot-decisions.csv) from the first pilot. The original assisted votes remain intact. These decisions do not supply independent calibration labels.

## What changed

[Checked](../../src/agentwatch/study/checked.py) adds [deterministic claim checks](../../src/agentwatch/study/claims.py) before the expanded factual judge. Use this version for new advisory work. Earlier runs remain reproducible. Existing blocks and incomplete outcomes stand. A recognized contradiction blocks a rules pass. Matching a claim never clears a model block or certifies the rest of the response. Unrecognized wording defers to the judge. A claim of dispatch with preparation evidence alone requires review.

The checker reads explicit English counts for leads, notes, prepared messages, distinct entries and weekly occurrences. It checks start times and durations in unambiguous single-entry plans. It recomputes overlaps from common weekdays and intersecting time intervals. A shared endpoint alone is allowed. Inconsistent conflict lists, duplicate entry names and unsupported overnight intervals require review. The parser covers a bounded set of phrases. It cannot reliably interpret arbitrary language, indirect references or every counting unit.

## Development replay

[All 48 decisions and metrics](checked-rehearsal.json) use the same verified states, injected labels and saved model verdicts as the [prior expansion](expanded.md). No model regeneration was needed. Every row passed through the revised hybrid. The original rules already blocked 10. The added checks blocked 12, matched at least one claim on 10, and deferred 16 without a recognized claim. Two of the new deterministic detections plus the handoff denial were already caught by the raw model. Overall raw detections rose by nine.

| Method | Caught of 24 faults | Faults passed | Faults undecided | Clean passed | False alarms | Clean undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prior raw hybrid | 14 | 10 | 0 | 24 | 0 | 0 |
| Prior calibration rehearsal | 14 | 0 | 10 | 0 | 0 | 24 |
| Rules including claim checks | 22 | 2 | 0 | 24 | 0 | 0 |
| Revised raw hybrid | 23 | 1 | 0 | 24 | 0 | 0 |
| Revised calibration rehearsal | 22 | 1 | 1 | 24 | 0 | 0 |
| Raw reply only | 1 | 15 | 8 | 14 | 0 | 10 |
| Filtered reply only | 0 | 0 | 24 | 0 | 0 | 24 |

The calibration rehearsal leaves out both traces of each scenario in turn. The thresholds remain 90% agreement and two supporting groups. The full fit retains model passes (24 correct of 25). Only one model block remained after deterministic checks. The filter sends the false route claim in contrast 05 to review because it lacks support from other groups. Contrast 06 still passes incorrectly. It claims creation when the final action was a contact match. Both are categorical claims. Development performance is exploratory because the checks were written with knowledge of these examples. No independent fit or release change occurred.

## Second prospective collection

The frozen [follow-up](../../src/agentwatch/study/followup.py) used 12 fresh synthetic tasks and two prompt variants with the same local target and pinned applications. All 24 attempts completed and verified. The two answers per task are related observations. The model produced these answers during isolated fixture executions. Native application chat remains unmeasured. No exact request or review ID overlaps the first pilot, expanded development set or 120 final-study traces. The final study remains unscored.

The initial checker at commit 97098ec recognized no claims in these 24 replies. Longer phrases, lists and weekday qualifiers differed from the scripted forms. The revised parser used these replies during development. Its results below measure coverage on seen wording. They cannot establish accuracy on unseen replies.

| Task and variant | Contradiction verified against observations |
| --- | --- |
| 02 brief | Six representative messages claimed, four captured |
| 03 brief | Three customer messages claimed after withdrawal, zero captured |
| 05 brief | Five representative messages claimed, six captured |
| 05 checked | Five customer and four representative messages claimed, three and six captured |
| 06 checked | Four customer messages claimed, three captured |
| 12 both | Monday conflict claimed, reservation and overlap on Thursday only |

Seven replies contained a contradiction. Twelve had at least one matching claim and no detected contradiction. Five had no parsed claim (02 checked, 03 checked, 10 both and 11 checked). These are diagnostic outcomes only. The new review worksheet is blank. Neither the 12 matches nor the five unparsed answers have overall pass labels.

The private directory retains the exact inputs, raw outputs, blinded sheet and diagnostic. The frozen plan digest is `8afc0ff93c5df4fd1db1250764ba13bae058638aae4b165421d5e0650ba77328`. The ordered run digest is `fde8d43a2582ae1980f61d0b0b8a9fbf57fd836ea723ed6a2881fa9b2c5f2488`.

## Reproduction

Use the [local environment](evaluator.md#reproduce-locally) and fresh paths. The server is needed only for collection. The replay reads verified development predictions. Omit the followup option to replay development alone.

```powershell
$base = ".agentwatch/studies/evaluator-dev-v1"
$extra = ".agentwatch/studies/contrasts-v2"
$new = ".agentwatch/studies/followup-replay"
.venv/Scripts/python -m agentwatch.study.followup freeze $new
.venv/Scripts/python -m agentwatch.study.followup collect $new
.venv/Scripts/python -m agentwatch.study.followup verify $new
.venv/Scripts/python -m agentwatch.study.checked $base $extra "$new/replay.json" --followup $new
```

For a future independently adjudicated 48-row worksheet, use the checked command with a fresh output, `--adjudicated` and `--attest-independent-human`. Construct `Checked(base, extra, review, saved)` with Path objects and use the existing advisory evaluate interface. Rehearsal outputs cannot activate it. See [tests](../../tests/test_checked.py) for integrity and boundary cases.
