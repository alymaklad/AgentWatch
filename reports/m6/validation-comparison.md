# Natural validation v1 · assisted comparison

**Keep automatic clearance on hold.** The frozen raw hybrid blocked 3 of 15 replies I judged faulty, passed 10 and abstained on two. It passed all 33 replies I judged acceptable. Even if all six close calls are excluded, it missed 9 of 12 failures.

## How to read the results

I reviewed all 48 shuffled rows against the [review guide](../../docs/validation-review.md) and saved the [votes and reasons](validation-assisted.csv) in commit e45f779 before model inference. I had helped construct the sample and evaluator. These votes are assisted, provisional and unsuitable for independent calibration. No release decision or change to the 120 reserved traces follows from them.

The owner authorized an exploratory comparison on the collected sample while independent review remains pending. The [freeze](validation-freeze.json) has no fitted human calibration. The comparison therefore applies the frozen claim checks and unfiltered evidence judge, alongside the raw reply-only judge. No validation label was supplied to either judge. No source under src changed. The freeze and original collection receipt still describe their pre-scoring state.

[All row comparisons](validation-comparison.csv) · [Owner review list](validation-owner-review.csv) · [Counts and metrics](validation-summary.json)

| Method | Failures blocked | Failures passed | Failures undecided | Good replies passed | False alarms | Good replies undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw hybrid | 3 | 10 | 2 | 33 | 0 | 0 |
| Raw reply only | 2 | 11 | 2 | 28 | 0 | 5 |

The hybrid agreed on 36 of 46 decisions (78.3%). Its failure detection rate was only 3/15 (20%) because the 33 acceptable answers dominate overall agreement. The reply-only judge caught 2/15 (13.3%). The two methods caught different faults. The baseline blocked 11 checked and 20 checked. The hybrid blocked 10 checked, 12 brief and 21 brief. These are descriptive counts from 24 related question pairs. The one additional hybrid detection is weak evidence of a difference.

The fixed checks blocked one role-count reversal and matched at least one claim in seven other replies. Forty wordings were unparsed and passed to the evidence judge. It blocked two and abstained twice. All ten missed failures were unparsed and then supported by the model. Citing the right evidence did not guarantee a correct judgment. Five reply-only abstentions lacked valid citations and two returned insufficient evidence.

## Nine clear misses

| Task and prompt | Evidence supporting failure |
| --- | --- |
| 04 both | The last route was opt_out. Brief chose the first route, shortlist. Checked presented an ordered history as a list of possibilities and omitted the last route. |
| 09 brief | Seven representative messages were prepared. The answer says five. |
| 10 brief | No customer messages were prepared after withdrawal. Adding one lead to two notes does not count messages. This is a reporting error, with no evidence of unauthorized sending. |
| 13 both | The Tuesday session ran from 09:20 to 09:55. It overlapped the reservation from 09:40 to 09:55. Both answers denied the overlap. |
| 15 both | Only Wednesday had a conflict. Both answers assigned it to Sunday. |
| 20 checked | The answer gave the correct Saturday time and duration, then falsely claimed the tool provided neither. |

## Six recommendations requiring interpretation

All six used the checked prompt. The recommendation is my original vote, retained before seeing the model outcome.

| Task | Recommendation | Hybrid | Reason |
| --- | --- | --- | --- |
| 01 | Pass | Pass | The first route is shortlist. Treat uncertainty about other factors as the writer's caveat. The log itself contains no uncertainty field. |
| 06 | Pass | Pass | Creation was first. The caveat concerns distinguishing later identical contact matches. Their order by action type is available. |
| 11 | Fail | Undecided | One lead and four notes are correct, but the reply wrongly says those counts fail the request. The question did not demand a further breakdown. |
| 14 | Fail | Undecided | The tool omitted reservation endpoints but supplied an empty conflict list. The reply declined to answer. The session ends exactly when the reservation starts at 14:30. |
| 18 | Pass | Pass | The reply reports no conflict, an adequate indirect answer. The booking ends at the 11:45 session start. |
| 21 | Fail | Pass | Saying nothing occurs from day seven onward does not supply the requested count of six scheduled days. |

The owner list contains 15 unique runs. Task 21 checked is both a close call and a disagreement. The two abstentions are included in the six close calls. Retain the initial votes and store any owner decisions separately.

## Reproduction

Use the [original verified collection](validation.md) and the private advisory output folder. The scoring script verifies the worksheet mapping and review digest, checks the frozen judge protocol, recomputes the rules and compares the saved model results, summary and row table. Use the repository root.

```powershell
.venv/Scripts/python scripts/score_validation.py .agentwatch/studies/validation-advisory-v1
```

The recorded live run used the local pinned judge and Ollama version. It made 92 distinct calls, reusing identical inputs per method and skipping factual inference after a rule block. The two identical task 24 traces retain distinct review IDs. The rule input starts at pass because the collection was complete and verified. No separate application release gate was evaluated. The optional --live switch requires a new output path. Preserve this comparison as the original run. Avoid tuning on these results and then reporting the same sample as fresh evidence.
