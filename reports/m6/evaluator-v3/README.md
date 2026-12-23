# Evaluator V3 development checkpoint

This page describes the first prototype at commit `578eb7a`. See the [frozen candidate and third collection](candidate.md) for the subsequent challenge, decisions and validation receipt.

V3 is an advisory prototype. The [six owner approvals](../evaluator-v2/validation-approvals.csv) confirm five failures and one pass from the [second review](../evaluator-v2/validation.md). The original review and predictions are unchanged. These approvals settle the project decisions. Independent human review is still pending.

## What changed

The [new verifier](../../../evaluator_v3/verify.py) calls frozen V2 first, preserving earlier blocks, incomplete executions and unavailable evidence. It uses V2's existing model output and checks specific English statements against the observed records. It receives no review decisions or task identifiers.

- **Order and scope.** An explicit chronological list establishes the first route. Listing several routes without selecting one cannot answer a single-position question.
- **Counts.** Check whether the reply denies visible separate totals or omits a zero implied by an empty recipient list. Read two labeled lines or two recipient clauses in either order. Clearing an undecided answer requires agreement between the complete text, extracted quantities and observed counts.
- **Schedules.** Distinguish an overlap later in a session from an overlap at its start. Check denials of scheduled sessions, explicit overlap statements and missing durations. The owner approved interpreting “at this time” literally when it follows the start time.

## Replay

| Development material | V2 | V3 |
| --- | --- | --- |
| Second sample, 22 failures | 13 caught, 2 passed, 7 undecided | 22 caught |
| Second sample, 26 acceptable | 25 passed, 1 undecided | 26 passed |
| First sample, 15 failures | 14 caught, 1 undecided | Unchanged |
| First sample, 33 acceptable | 33 passed | Unchanged |
| Earlier pilot, 60 replies | 40 passed, 16 blocked, 4 undecided | Unchanged |

The ten changes on the second sample are recorded by blind ID and reason in the [development results](development.json). The five earlier undecided replies remain open. The pilot row counts decisions only.

To reproduce this historical checkpoint, use commit `578eb7a` and the original private files with `.venv/Scripts/python -m evaluator_v3.replay`. The current command checks the frozen candidate.

## Limits

The second sample informed the new rules. Full agreement on it measures how well those examples are handled. The rules recognize limited wording and may miss paraphrases or misread a caveat. Before freezing V3, test new phrasing, alternate time expressions, negations and evidence that changes the correct answer. Use a fresh sample after freezing to evaluate performance. The reserved 120 traces remain unscored and release behavior is unchanged.
