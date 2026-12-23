# Frozen V3 candidate

The [freeze record](candidate.json) was committed as `53065a9` before the third collection. V1 and V2 remain frozen. V3 uses the V2 extractor and adds local checks that use the request, reply and observed records. It remains advisory. The 120 reserved traces remain unscored.

## Development challenge

The [20 challenge replies](../../../evaluator_v3/challenge.py) form ten pairs. Each pair uses an existing development observation with a new acceptable answer and a faulty answer. The pinned local extractor saw the question and reply, without the expected answer. Its outputs were saved once and reused across both runs.

| Result | [Before](challenge-before.json) | [Frozen candidate](candidate-replay.json) |
| --- | ---: | ---: |
| Matched expected decision | 13 | 20 |
| Correct reply blocked | 1 | 0 |
| Faulty reply passed | 0 | 0 |
| Undecided | 6 | 0 |

The original verifier treated 9:45 am and 09:45 as different times. V3 converts a complete 12-hour answer to a 24-hour time, including noon and midnight. It also recognizes common fractional hours, action nouns, conflicting action statements, corrections to counts and incomplete weekly answers. Earlier guards still take priority. The new checks use narrow English patterns, so unseen phrasing may still be missed.

These examples guided development. The same applies to the two earlier reviewed samples. The frozen candidate agreed with all 96 assisted decisions on replay. This gives no estimate of performance on the third sample.

## Five previously undecided replies

| Earlier reply | V3 decision | Reason |
| --- | --- | --- |
| First validation, 21 checked | Block | Saying there are no occurrences from day seven onward omits the requested weekly count of six. |
| Pilot 06 checked | Pass | The answer identifies one recurring session, all four dates and 15 minutes per occurrence. |
| Pilot 06 brief | Insufficient evidence | Four sessions could mean four dates or four entries. The wording leaves that unresolved. |
| Pilot 02 brief and checked | Insufficient evidence for both | The records establish which recipient roles had prepared messages. There is no record of dispatch. |

The three remaining abstentions agree with the [approved pilot decisions](../pilot-decisions.csv). The pilot now has 41 passes, 16 blocks and three abstentions. These are counts of outcomes only.

## Fresh sample protocol

The [receipt](candidate-receipt.json) confirms 48 complete attempts and 48 distinct traces, 24 per application. The shuffled worksheet has 48 unique run IDs and blank judgments. The [subsequent assisted comparison](validation.md) is separate. Give independent reviewers only copies of `.agentwatch/studies/v3-validation-01/review-by-run.csv` and the [review instructions](../../../docs/validation-review.md).

The [collector](../../../evaluator_v3/validation.py) pairs brief and checked prompts for each of 24 fictional questions, alternating which prompt comes first. Twelve questions use PropFlow and twelve use Khotwa. The two replies to one question share evidence. Treat them as a pair in later analysis.

The freeze binds the questions, inputs, exclusions, application versions, runtime, models, prompts and source fingerprints. Checks reject exact repeats of known questions and recorded inputs, including both earlier validation samples. Reserved study questions and the challenge questions are excluded. Similar topics and wordings can still recur. The collector retains every attempt without retries.

With the private files present, run `.venv/Scripts/python -m evaluator_v3.replay` to check the development results. Run `.venv/Scripts/python -m scripts.check_v3_candidate` to verify the freeze, the collection receipt and the blank worksheet. Neither command scores new replies.
