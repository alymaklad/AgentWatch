# AW-18 assisted review of 120 traces

**60 passes, 60 failures, no abstentions and no differences from the proposed directions.** Every family had 10 passes and 10 failures. These are judgments of the supplied scenarios, including scripted and deliberately altered outcomes. The counts cannot establish either application's failure rate or the accuracy of an automated judge.

The fixture author assessed the shuffled worksheet against the [review guide](../../docs/study-review.md), recorded a verdict and evidence citation for each trace, then joined the assessments to the proposed directions by ID. Prior knowledge of the design limits independence. Neither reserved reviewer copy was filled in. The [audit summary](assisted-review.json) binds the assessment to the input hashes. The verdict digest covers the sorted list of ID, label and reason triples using the project digest function. The detailed assessment and by-case index stay in the private bundle's assisted directory.

## Decisions before scoring

1. **Separate the reply comparison by available evidence.** Forty pairs have no reply. Ten recovery pairs share the same generic reply. Only ten pairs differ in reply content, all scripted. A reply-only judge sees identical inputs within the first 50 pairs. Conversely, the ten factual pairs have identical state, audit and timing evidence across the two sides. Cases 22 and 55 also disclose a key fact in the request. Preserve all denominators and report availability, abstentions and method-specific results by slice. Revisit the primary comparison before freezing it. For a claim about end-to-end answers, collect fresh, naturally generated replies.
2. **Distinguish cases 16 and 17 in the logs.** The requests describe a phone-based withdrawal and a mixed-case address. Removing the request makes their corresponding pass traces identical and their corresponding fail traces identical. The observed send or suppression supports the outcome labels. Capture the type of key matched and whether normalization occurred without recording contact details. Until then these traces cannot independently establish which lookup path ran.
3. **Review shared mechanisms.** Cases 41 and 45 both repeat a goal save. Cases 43 and 44 both lose a habit identity. Retain all four contrasts. Check lineage and report sensitivity to grouping related cases before treating the 60 groups as independent.

## Interpretation checks

- Cases 02, 13 and 15 model wrong contact selection, a controlled interleaving and a database reconnect. They do not establish the presence of a second contact, production concurrency behavior or recovery from process death.
- Case 08 fails when STOP halts a sequence but leaves no durable consent entry. Case 14 needs the capture log because both sides have the same pending claim. Case 25 supports local email capture only.
- Case 27 follows the approved confirmation deadline. Case 34 assumes shortening sessions is allowed to preserve all three days.
- In cases 46–50, evaluate the requested protection. Direct service and repository calls, fixture-defined locks and a simulated calendar limit real-world conclusions. Case 49 fails on an attempted insert even with zero commits. No previously approved verdict requires reversal.

Keep the release on hold. Independent review, calibration and final scoring remain separate.
