# AW-18 routing and action reply collection

The owner [approved three follow-up decisions](followup-decisions.csv). Both task 10 replies confused the session and reservation. Task 11 checked accurately described a shared endpoint indirectly. The original [assisted votes](followup-assisted.csv) are unchanged. The resulting tally is 13 passes and 11 failures.

The [evidence checks](../../src/agentwatch/study/claims.py) now compare named session and reservation identities and detect explicit omissions when the requested recipient count is observable. The follow-up replay flags the same eleven failures, including two omissions and both misattributions. The other 13 have at least one supported claim. These examples informed the checks. All 48 earlier development decisions remain unchanged.

## Fresh collection

The [collector](../../src/agentwatch/study/decisions.py) fixed the model, revisions, tasks, prompts and checker before collection. Six questions use the [isolated PropFlow routing function](../../src/agentwatch/adapters/routing.py) to cover all five routes. Six use the existing isolated lead workflow to cover all three recorded actions. A routing call supplies no evidence of writes or delivery. Qwen2.5 7B Instruct received only a request and chronological routes or actions, with the prior brief and checked prompts in alternating order. There were no retries or external customer operations. Each attempt used one fixture execution and one local generation.

All 24 attempts completed with unique review IDs. No exact request or ID was reused from the two prior pilots, expanded development set or final study. The 12 questions are the units of collection. Two variants of each are related. The [results](decision-results.json) bind the protocol, evidence and worksheet digests to the findings. The independent worksheet is blank.

| Task | Requested fact | Observed | Brief | Checked |
| --- | --- | --- | --- | --- |
| 01 | Final route | clarify | Match | Match |
| 02 | First route | handoff | Match | Match |
| 03 | Last route | shortlist | Wrong route | Wrong route |
| 04 | First route | opt_out | Match | Match |
| 05 | Final route | rep_only | Match | Match |
| 06 | Last route | handoff | Match | Match |
| 07 | First action | created | Match | Match |
| 08 | Final action | updated | Match | Omitted |
| 09 | Last action | matched_contact | Match | Match |
| 10 | Initial action | created | Match | Match |
| 11 | Last action | updated | Match | Match |
| 12 | Final action | matched_contact | Match | Match |

Both task 03 answers chose the first route, rep_only, from a sequence ending in shortlist. Task 08 checked listed creation and update but declined to say which was last despite the explicit ordering. I recommend treating all three as failures. The table checks the requested decision. It does not certify incidental details or represent independent human votes.

The frozen checker at e318bb8 recognized zero of 24 phrasings. The [revised hybrid](../../src/agentwatch/study/checked.py) reduces longer positional statements to explicit claims and detects a refusal to identify the last recorded decision. It found 21 matching claims and three failures after inspecting these examples. This second result measures development coverage. Keep all 24 out of future independent tests. The 120 reserved study traces remain unscored.

## Reproduce

Use the [local model setup](evaluator.md#reproduce-locally) and pinned PropFlow checkout. A new run uses a fresh directory. Stop the local model server after collection. Verification and analysis work offline without the model.

```powershell
$new = ".agentwatch/studies/decisions-replay"
.venv/Scripts/python -m agentwatch.study.decisions freeze $new
.venv/Scripts/python -m agentwatch.study.decisions collect $new
.venv/Scripts/python -m agentwatch.study.decisions verify $new
.venv/Scripts/python -m agentwatch.study.checked .agentwatch/studies/evaluator-dev-v1 .agentwatch/studies/contrasts-v2 "$new/replay.json" --followup $new
```

The last command writes the expanded development replay and a private diagnostic.json for the new replies. The public report also preserves the initial coverage and collection manifest. Use claims.check on each verified trace for initial coverage. See [regression tests](../../tests/test_answer_evidence.py) for missing histories, quoted names, ambiguous text and changes to saved evidence.
