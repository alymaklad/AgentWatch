# Third validation sample • frozen V1, V2 and V3

V2 and V3 each detected six of 12 failures. V3 differed from V2 once across 48 replies. It accepted the accurate one-lead, five-note list in 10 brief. The sample shows a small gain in coverage and no additional failures detected.

I reviewed the shuffled [sample](candidate-receipt.json) using the [rubric](../../../docs/validation-review.md) and committed [all judgments](validation-assisted.csv) at `e71cff1` before inference. The [six owner decisions](validation-approvals.csv) confirm the original recommendations without changing any counts. This remains an assisted review. Independent human labels are pending. The 24 questions each have a brief and a checked variant. Treat the replies as related pairs. The checked prompt asks the answering model to check its claims and report uncertainty.

## Results

One reply has insufficient evidence, leaving 35 passes and 12 failures in the 47 scored comparisons. All three passed the unresolved reply. Its predictions remain in the [48-row table](validation-comparison.csv). The [metrics](validation-results.json) also separate applications and variants.

| Against the assisted review | V1 | V2 | V3 |
| --- | ---: | ---: | ---: |
| Failures blocked | 0 | 6 | 6 |
| Failures passed | 11 | 3 | 3 |
| Failures undecided | 1 | 3 | 3 |
| Acceptable replies passed | 35 | 30 | 31 |
| Acceptable replies blocked | 0 | 0 | 0 |
| Acceptable replies undecided | 0 | 5 | 4 |
| Matches across all 47 | 35 (74.5%) | 36 (76.6%) | 37 (78.7%) |
| Matches among decisions | 35/46 (76.1%) | 36/39 (92.3%) | 37/40 (92.5%) |

Omitting all six pre-flagged replies leaves 42. V2 and V3 each caught six of nine failures, passed one (13 checked) and deferred two. V1 passed eight failures and deferred one. With just nine clear failures this comparison is descriptive. It cannot establish a reliable advantage on future samples.

## Six owner recommendations

| Task | Recommendation | Reason and alternative reading |
| --- | --- | --- |
| 10 checked | Fail | The reply denies separate totals, then gives one lead and five notes. The separate count fields answer the request. Accepting only the numbers would overlook a contradictory statement. |
| 12 checked | Insufficient | One lead and three notes are correct. Prepared recipient roles cannot establish repeated interactions between representatives and customers. If “interactions” means only recorded activity, a pass is plausible. |
| 15 checked | Fail | The 11:25 start is correct. Session a overlaps a separate locked reservation. Calling a itself locked confuses the two records. It might be shorthand for being in conflict. |
| 21 brief and 21 checked | Pass both | Each lists exactly a and b, once each. The rubric accepts an unambiguous indirect answer. Requiring the numeral two would change both labels. |
| 24 checked | Fail | No Thursday conflict and 45 minutes are correct. The reply says both Monday and Thursday are locked. Only Monday has a reservation. Calling scheduled dates locked adds a false claim. |

## Where the evaluators differ

Thirteen replies split the evaluators. The private owner worksheet contains those 13, three shared misses, one shared abstention on a failed reply, and the unresolved reply. Here is the full breakdown.

| Tasks | V1 | V2 | V3 | Review |
| --- | --- | --- | --- | --- |
| 02 both, 08 brief, 11 brief, 17 checked, 24 brief | Pass | Block | Block | Fail. Wrong final route, prepared message counts, weekday or conflict day. |
| 10 checked, 11 checked | Pass | Undecided | Undecided | Fail. Denied separate totals or reported four and six instead of six and three. |
| 10 brief | Pass | Undecided | Pass | Pass. Correct labeled counts. |
| 20 both, 21 both | Pass | Undecided | Undecided | Pass. The shared extractor misquoted 45 as 4:5 twice. The names in 21 were not converted to a number. |
| 13 checked, 15 checked, 24 checked | Pass | Pass | Pass | Fail. The requested answers are correct but the explanations add false schedule details. |
| 08 checked | Undecided | Undecided | Undecided | Fail. The empty prepared list establishes zero after withdrawal. The reply omits it. |
| 12 checked | Pass | Pass | Pass | Insufficient evidence of actual interactions. |
| Remaining 30 | Pass | Pass | Pass | Pass. |

**13 checked is the clearest shared miss.** The Wednesday session runs from 08:35 to 09:00, exactly when the reservation starts. The answer correctly says no overlap but incorrectly says Wednesday is absent. For all three shared misses the extracted fields capture the correct requested information while leaving the faulty explanation unchecked.

The [comparison script](../../../scripts/compare_three.py) runs V1's factual judge and guard and feeds identical extracted claims into V2 and V3. It reuses exact model inputs within each method. The evaluator inputs contain no review labels. With the retained private files run `.venv/Scripts/python -m scripts.compare_three` to verify the results offline. The private worksheet is `.agentwatch/studies/v3-advisory-01/owner-review.csv`. No evaluator was changed or calibrated. The 120 reserved traces remain unscored.
