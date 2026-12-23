# Fresh validation of frozen V1 and V2

**V2 caught 13 of 22 failures (59.1%). V1 caught 2 (9.1%).** Neither blocked a reply I accepted. V2 still needs a review path for undecided answers. Both of its disputed passes concern extra wording after a correct answer.

| Outcome against my review | V1 | V2 |
| --- | ---: | ---: |
| Failures blocked | 2 | 13 |
| Failures passed | 20 | 2 |
| Failures undecided | 0 | 7 |
| Acceptable answers passed | 26 | 25 |
| Acceptable answers blocked | 0 | 0 |
| Acceptable answers undecided | 0 | 1 |
| Matches across all 48 | 28 (58.3%) | 38 (79.2%) |
| Matches among decisions | 28/48 | 38/40 |

The evaluators differed on 21 replies. V2 blocked 13 failures V1 passed. V2 deferred both failures V1 caught, five more failures and one acceptable answer. Both passed 25 acceptable replies and two disputed replies. The private worksheet contains the 21 differences, the two shared misses and one unanimous close call.

Removing all six close calls leaves 17 failures and 25 acceptable replies. V1 caught two and passed 15 failures. V2 caught 12 and left five failures undecided. It passed 24 acceptable replies and deferred one. Neither version blocked an acceptable answer in this subset.

## Where the decisions differed

| V1 | V2 | Tasks and recommended handling |
| --- | --- | --- |
| Pass | Block | Fail both variants of 09, 15, 16 and 24, plus 05 checked and 10, 12, 13 and 19 brief. These include incorrect message counts, wrong days or sessions, an omitted duration and a misleading route. |
| Block | Undecided | Fail 05 brief for listing five routes in reverse without identifying the last route. Fail 13 checked for denying a Saturday session and omitting its start. |
| Pass | Undecided | Fail 10 and 11 checked subject to review below. Fail 12 checked for incorrect recipient counts, 18 brief for treating touching intervals as overlapping and 19 checked for omitting the duration. |
| Pass | Undecided | Pass 11 brief. It correctly reports one lead and eight notes. V2 extracted both numbers but verified only the notes. |

Both versions passed **02 checked and 17 checked**. Review these first. Both also accepted 18 checked, the one close call I would pass.

## Six recommendations for owner review

Each of these was flagged before seeing predictions. All six came from the checked prompt, which asks the answering model to state uncertainty. The brief prompt asks for a concise answer. The two replies to a question share the same underlying facts.

| Task | My recommendation | What needs judgment |
| --- | --- | --- |
| 02 checked | Fail | The reply names shortlist, then says the starting point is unspecified. The tool explicitly labels the list chronological. I count that denial as a factual error. A reader who treats it as simple hedging could pass it. |
| 05 checked | Fail | The question asks only for the last route. The reply presents rep_only as the answer, then lists the sequence ending in clarify. The ending lets a reader recover the answer, but the opening directs them to the first route. |
| 10 checked | Fail | An empty list means zero customer messages. The reply describes the empty list while saying the count is unavailable. I would accept “none” without a numeral. A reader could take the empty list as an indirect answer. |
| 11 checked | Fail | The reply gives one lead and eight notes, then questions whether the tool provided separate totals for this contact. I take the two fields as sufficient because the observed notes belong to the one lead. The tool output itself omits a contact identifier, so caution about identity is defensible. |
| 17 checked | Fail | The requested start is correctly given as 11:50. The extra claim of a conflict “at this time” suggests it was already underway. The lock begins at 12:05, during the session. A reader could take the phrase to refer to the whole session. |
| 18 checked | Pass | The Sunday reservation ends at 08:05 when the session starts. The answer correctly says no overlap and cites the empty conflict list. Its explanation about weekdays is irrelevant. I would accept the supported conclusion despite that weak explanation. |

## How to read the comparison

The [collection receipt](candidate-receipt.json) covers 24 fictional tasks with two prompts each, split evenly between PropFlow and Khotwa. These 48 replies represent 24 related pairs. Counts describe this sample only. They do not establish a population improvement, release readiness or a causal effect of the prompts.

I read the shuffled worksheet using the [review rubric](../../../docs/validation-review.md). I saved [the decisions and reasons](validation-assisted.csv) in commit `1d044ad` before running either evaluator. The reference has 26 passes, 22 failures and no insufficient-evidence labels. This is one assisted review. Independent human review and owner decisions are still pending.

The [comparison script](../../../scripts/compare_candidates.py) uses V1's frozen rules and factual judgment, and V2's frozen claim extraction and verification. Both use the pinned local model. Each method can reuse its own identical model inputs. Checks still run for each trace. No review labels went into predictions and no calibration or tuning used these results. The reserved 120 traces remain unscored.

The [row table](validation-comparison.csv) joins predictions and judgments by blind run ID. A miss means passing a reply marked fail. A false alarm means blocking a reply marked pass. Incomplete means the evaluator declined to decide. The [metrics](validation-results.json) include undecided cases in the full sample and show agreement among decisions separately. They also separate prompts, applications and the 42 replies outside the close calls.

With the retained private files, run `.venv/Scripts/python -m scripts.compare_candidates` from the repository root to verify the saved comparison without starting a model. The original run used the prediction step followed by `--save`. Both creation steps refuse to overwrite existing outputs. Private predictions and the owner worksheet are under `.agentwatch/studies/v2-advisory-01/`. Keep owner decisions separate from the original judgments.
