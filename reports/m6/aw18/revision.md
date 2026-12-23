# AW-18 Phase 2 review of cases 14, 25 and 43

The revised exploratory set has **60 passes, 60 failures and no insufficient judgments**. Each of the 60 pairs has one pass and one failure. These counts describe the reference judgments. Evaluator accuracy remains unknown.

I reviewed the six revised traces using the owner's interpretation of the [earlier evidence](phase2.md). I also prepared the tests and knew their design. This was an AI-assisted review without an independent reviewer. No additional owner ruling appears necessary for the local scenarios. The original draft and scoring hold remain in place. Any later analysis must identify the revised evidence and review method explicitly.

## What changed

| Case | Earlier judgment | Revised judgment | Evidence |
| --- | --- | --- | --- |
| 14 | Insufficient / fail | Pass / fail | After the timeout the retry stayed pending. Reading the inbox confirmed one receipt in the first run and two distinct receipts for the same message in the second. |
| 25 | Insufficient / insufficient | Pass for email / fail for SMS | The same internal reminder receipt supports both comparisons. It explicitly identifies email and matches the outbound message ID and acknowledgment. |
| 43 | Fail / fail | Pass / fail | Two syncs preserved seven daily entries at 07:45 in the control. Introducing a second habit identity produced fourteen entries. All writes stayed within January 5–11, 2026. |

### What the tests establish

**PropFlow.** A local email test connector saved receipts in a separate database. In case 14 the test simulated a lost acknowledgment and retried preparation before reopening the inbox. PropFlow declined another send while pending. The test harness used the first receipt to update the message through PropFlow's status function and read the saved status back. The duplicate was deliberately injected at the connector. This establishes local acceptance only. Real delivery and automatic recovery by PropFlow remain untested. Case 25 retains the two original scripted answers.

**Khotwa.** The scheduler includes yesterday. Using January 6 UTC and looking five days ahead covers the required Monday through Sunday. Both runs started with a full week. The test inspected the entire occurrence table and the scheduler's write log. The duplicate run simulated losing the original habit identity by creating a second habit before the second sync. No application code changed.

## Audit trail

The [six judgments](revision-review.csv) replace six earlier IDs in a [separate 120-row record](revision-decisions.csv). The other 114 decisions, including case 46, are unchanged. The [audit](revision-audit.json) records fingerprints for the original pairs, local captures, test programs, revised evidence and decisions. The review shows a consistent message alias within each run after the original identifiers are checked. A second capture reproduced the same normalized records.

| Case | Previous ID | Revised ID |
| --- | --- | --- |
| 14 | 755140e55f38ef78 | ee34de75539de0e1 |
| 14 | ff63efac51727d04 | 75f143f99676ebd8 |
| 25 | 703827785cb87ba3 | fc040c775341dfca |
| 25 | 1111be82c0c56a16 | 07ac0ff8aa8816e6 |
| 43 | 59e9cde53342d2cc | e53588760c671379 |
| 43 | c661af7d3b174831 | 458da9cc72beefe7 |

Run `.venv/Scripts/python -m scripts.aw18_revision.decisions` with the private files to verify both records. It prints the historical result first. The original capture command was `.venv/Scripts/python -m scripts.aw18_revision.bundle --capture`. It refuses to overwrite `.agentwatch/studies/aw18-revision-03`. Fresh raw identifiers vary, so keep the archived capture to verify its exact fingerprint. No automated holdout scoring ran.
