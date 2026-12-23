# Evaluator V2 · candidate 1

This page records the freeze and collection checkpoint. The [subsequent comparison](validation.md) evaluates both frozen versions on the fresh replies.

**Frozen in commit 367bb1b before collection.** The [candidate record](candidate.json) binds the evaluator, extraction model, target model, prompts, application versions, runtime versions, source fingerprints, sample design and exclusion list. Its protocol digest includes the private task definitions. The original [V1 freeze](../validation-freeze.json) remains intact. This is an advisory candidate, with no deployment or release approval.

## Changes since the first prototype

- Check for a reply that wrongly rejects a sufficient aggregate answer by inventing an individual breakdown requirement. The specific check requires a single lead, all notes attached to that lead, a request for totals and an explicit claim that the request is unmet.
- Read action nouns such as “an update” and quantities that include their units. Keep requiring a supporting quote and a nearby matching unit for counts. Count distinct names when the reply separately states the number.
- Distinguish a question about duration from a request to count occurrences. Check explicit negative overlap language and keep partial date ranges separate from weekly totals.
- Preserve earlier deterministic blocks, missing evidence and contradictory claims. An unverified extra claim still prevents a pass. The prototype's model prompt, saved extractions and labels were reused for the development comparison.

## Development replay

| Same 48 reviewed replies | Prototype | Candidate |
| --- | ---: | ---: |
| Failures caught | 8 | 14 |
| Failures incorrectly passed | 1 | 0 |
| Failures undecided | 6 | 1 |
| Acceptable replies passed | 30 | 33 |
| Acceptable replies blocked | 0 | 0 |
| Acceptable replies undecided | 3 | 0 |

Compare the [prototype](comparison.json) and [candidate](candidate-comparison.json) decisions. The one remaining abstention is task 21 checked. A statement about day seven onward cannot establish the total number of scheduled days. The reviewer marked the omitted answer as a failure. The verifier does not convert a partial count into a weekly zero.

In the separate [60-reply pilot replay](candidate-pilot.json) the candidate returned 40 passes, 16 blocks and four undecided results. The [prototype](pilot.json) left ten undecided. These are outcome counts. The cases informed development and do not establish performance on unseen language.

## Fresh natural validation

The [collector](../../../evaluator_v2/validation.py) schedules 24 new questions with brief and checked prompt variants in alternating order. PropFlow contributes five routing histories, three lead-action histories and four count tasks. Khotwa contributes twelve scheduling tasks covering days, time, duration, overlaps and recurring entries. Variants share one question and should be analyzed together. All inputs are fictional and each attempt uses an isolated application component and a local target model.

The preflight checks exact requests against the 48 development traces, 60 earlier pilot replies, 48 previous validation runs and the 120 reserved final-study traces. It also checks prior inputs when available. Related mechanisms may recur. A different question or identifier alone cannot prove statistical independence.

The [collection receipt](candidate-receipt.json) records counts and digests only. The evaluator was not run on the new answers. Each attempt has its own blind ID derived from its run and trace, so identical answers need no replacement. The original review sheet remains private and blank. Provide independent reviewers with copies of review-by-run.csv and the [review instructions](../../../docs/validation-review.md) only. Keep their judgments separate from any subsequent model predictions. The 120 reserved final-study traces remain unscored.

## Verify

From the repository root with the local private folders present, run the following command. It replays the two earlier development caches against the candidate, verifies the committed receipt and reconstructs the blank worksheet. It does not start a model or score the new answers.

```powershell
.venv/Scripts/python -m scripts.check_v2_candidate
```

The original prototype caches retain their original summaries. To reproduce that historical checkpoint with its original command line, use commit 88a5866. Preserve the frozen candidate for comparison before making further changes.
