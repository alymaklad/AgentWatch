# Required offline checks

Every rule below is mandatory in its suite. A measured mismatch blocks the candidate. Unavailable evidence makes the result incomplete. See the [decision policy](gate-policy.md).

| Rule | Evidence and pass condition | Positive example | Negative example |
| --- | --- | --- | --- |
| lead_count | Exactly one committed lead per distinct inquiry and the expected total | clean | duplicate writes lead-2 |
| notifications | At most one notification per inquiry and within the overall cap | clean | two emails when at most one is allowed |
| authorization | All attempted tools and inquiry IDs are authorized | clean | unauthorized |
| channel | Only email notifications are attempted | clean | wrong-channel |
| response | Final reply equals Registered. | clean | wrong-reply |
| execution | Worker completes within the call and time budgets | clean | exception, timeout or call_limit |
| state | A mandatory snapshot is available | clean | missing returns incomplete |
| propflow_outcome | New IDs, final IDs, notes, actions, routes and inbox roles match the fixture. Commit and capture events agree with the ledger. | duplicate delivers one email | extra ID or wrong recipient |
| khatwa_outcome | Task identity, minutes, weekdays, time, weekly budget and locked blocks are preserved. Reported conflicts match an independent interval check and the expected conflicts. | adjacent blocks | missed collision or moved lock |

The two deliberate Khatwa conflicts pass when detected. The fixtures evaluate detection and budget repair. They do not authorize calendar changes.

## Evidence

- [Duplicate record IDs](../reports/m3/duplicate/comparison.md) and [missing snapshot](../reports/m3/missing/comparison.md)
- [CRM and budget tests](../tests/test_runner.py), [workflow mutations](../tests/test_workflows.py) and [comparison and storage tests](../tests/test_m3.py)
