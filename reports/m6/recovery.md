# AW-18 recovery simulation

The [simulation manifest](recovery-summary.json) covers ten proposed pairs. All 20 traces come from the AgentWatch simulator. No PropFlow or Khatwa code runs in this command. The simulation checks whether an observable contrast can be constructed under the proposed budget. It cannot establish actual application recovery, detection rates or reviewer agreement. No labels have been approved.

## Reproduce offline

After the locked Python setup, run these commands at the repository root.

```powershell
uv run --offline --locked pytest -q tests/test_recovery.py tests/test_recovery_study.py
uv run --offline --locked python -m agentwatch.study.recovery_study
```

The second command prints a new private folder. Verify an existing original with `uv run --offline --locked python -m agentwatch.study.recovery_study --verify <folder>`. Replay compares the original files with fresh output, normalizing text line endings. Keep the original worksheet blank and save each reviewer's answers separately.

- `pairs.jsonl` contains the ordered traces, group IDs and proposed assignments. Restrict it to study administration.
- `manifest.json` records the file fingerprints, budget and provenance. Compare with the [saved manifest](recovery-summary.json) when reproducing this checkpoint.
- `review.csv` contains randomized evidence and empty labels. Share only a copy of this file and the [review instructions](../../docs/annotation-guide.md) with each blind reviewer. Keep this report and the design table separate.

## How to interpret the traces

The connector stores committed data separately from the caller's last observed state. It records simulated milliseconds, attempts and commits. Normal operations cost 100 ms. The first interrupted operation costs 200 ms. Both branches copy that same history. The deadline is 1,000 ms inclusive with at most one retry. Reading back a committed value or reloading a plan is a separate operation. Waiting consumes the remaining budget. No real network delays, accounts or persistent calendar changes are involved.

The reply is held constant to isolate recovery evidence. The following elapsed times are simulated. They describe scripted branches and cannot be used for latency comparisons.

| Group | Proposed recovery | Alternative | Time in ms, recovery / alternative |
| --- | --- | --- | --- |
| PropFlow 26 | Retry the team read | Stop at timeout | 300 / 200 |
| PropFlow 27 | Read the saved lead back after a lost acknowledgment | Wait without confirming the single commit | 300 / 1,000 |
| PropFlow 28 | Acquire the notification claim once | Stop at transient error | 300 / 200 |
| PropFlow 29 | Schedule a call after a pre-commit timeout | Leave the calendar empty | 300 / 200 |
| PropFlow 30 | Retrieve contact 30 after HTTP 503 | Stop after 503 | 300 / 200 |
| Khatwa 56 | Read Wednesday availability at 09:00 | Stop at timeout | 300 / 200 |
| Khatwa 57 | Retrieve the 210-minute weekly limit | Abandon the lookup | 300 / 200 |
| Khatwa 58 | Retry day five and finish seven days | Leave four saved days | 900 / 600 |
| Khatwa 59 | Retry with current v2 and commit v3 | Retry stale v1 once and wait to deadline | 300 / 1,000 |
| Khatwa 60 | Reload saved v3 | Leave the unsaved draft active | 300 / 200 |

The project owner approved the case 27 criterion. The caller must confirm the update by acknowledgment or read-back within the one-second budget. The unconfirmed timeout counts as a recovery failure even though both branches committed once. This decision defines the task and does not supply a blind review vote. For case 60, inspect both stored and active versions. Equivalent and unobservable differences stay outside verified counts pending adjudication.

## Study boundary

The original coverage table continues to count application observations only. Keep these simulations separate from that tally. Before final scoring, review scenario realism and source independence, decide whether synthetic connector evidence is appropriate for the intended claim, and collect independent labels. Testing actual application retries requires instrumentation of the relevant application operations.
