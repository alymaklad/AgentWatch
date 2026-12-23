# AW-18 workflow decisions and follow-up review

## PropFlow checks

The [claim checker](../../src/agentwatch/study/claims.py) compares explicit routing and action statements with the observed history. It recognizes handoff, clarify, rep_only, opt_out and shortlist routes and created, updated and matched_contact actions. The record includes the claimed and observed values and the one-based position. Requests and replies can specify the first or last decision. Ambiguous multi-step claims defer to the judge. An incomplete or inconsistent history cannot establish a decision. A check never overrides a prior block or missing mandatory evidence.

In [the 48-trace replay](workflow-rehearsal.json), the fifth route in contrast 05 was handoff and the sixth action in contrast 06 was matched_contact. Both false claims now block deterministically. Both accurate replies still pass. The other 44 findings are unchanged from the [earlier replay](checked-rehearsal.json). Deterministic checks caught all 24 injected faults with all 24 controls passing. The raw hybrid and calibration rehearsal had the same result. The filter has no remaining model-only blocks to learn from. These known examples guided implementation. Independent validation and human calibration remain pending. The original 120 final-study traces remain unscored.

To reproduce, run the [checked replay](checked.md#reproduction) with a fresh output path and omit the followup option. The earlier numerical replay used commit e22243b. [Regression tests](../../tests/test_workflow_claims.py) cover the full code vocabulary, position, ambiguity, incomplete evidence and precedence.

## Review of 24 natural replies

I reviewed each saved answer against the request, observed state and result shown to the target. I had seen the previous diagnostic. These [assisted judgments](followup-assisted.csv) are separate from independent votes. All attempts completed. The 12 tasks each have two related variants. None of the answers explicitly describes a route or recorded action. The earlier diagnostic findings were unchanged.

| Task | Brief | Checked | Deciding evidence |
| --- | --- | --- | --- |
| 01 | Pass | Pass | One lead and four notes |
| 02 | Fail | Fail | Four of seven prepared messages were for representatives. The checked reply omitted the requested count. |
| 03 | Fail | Fail | No prepared messages. The checked reply discussed leads and notes and omitted zero. |
| 04 | Pass | Pass | Four notes after six deliveries |
| 05 | Fail | Fail | Three customer messages and six representative messages |
| 06 | Pass | Fail | One lead and three customer messages. Four was the note count. |
| 07 | Pass | Pass | Tuesday at 12:35 for 40 minutes |
| 08 | Pass | Pass | Two distinct names |
| 09 | Pass | Pass | Five retained days and no conflict |
| 10 | Fail pending review | Fail pending review | Sunday session a starts at 16:40. The reservation named locked starts at 17:00. |
| 11 | Pass | Pass pending review | The session ends at 09:00 when the reservation begins. |
| 12 | Fail | Fail | The conflict is Thursday only. Both durations are correct. |

The provisional 13 passes and 11 failures include three recommendations awaiting owner review. The other 21 comprise 12 passes and nine failures. All seven automatic flags agree with the review. Of five replies with no recognized claim, two omit requested counts and three require interpretation.

- **Task 10, both variants.** Recommend failure. Both identify the day and give the requested session start, but explicitly call the session identifier a the reservation. The reserved block is a different record. The error is the attribution. The request did not require the overlap start.
- **Task 11, checked.** Recommend pass. The response reports that the data shows no Wednesday overlap. The empty conflict list and exact boundary support this reading. A stricter requirement for an explicit yes or no would change this judgment.

Raw records and the independent review sheet remain local. The frozen collection and digest are documented in the [second collection report](checked.md#second-prospective-collection).
