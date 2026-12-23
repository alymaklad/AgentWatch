# PropFlow expansion · AW-18 preparation

The [v2 capture](propflow-v2-summary.json) produced 23 component observations without rejections. The [original capture](propflow-summary.json) recorded 21 observations and two rejections. Cases 11 and 18 already have workflow observations. Cases 26–30 remain [connector simulations](recovery.md). No release scoring has run.

## Owner-approved fixture revisions

| Case | Original observation | Approved decision |
| --- | --- | --- |
| 02 | The normalizer rejected the reserved US phone number. No usable contact reached matching. | Use fictional +1 202 555 0112 with punctuation and a matching stored canonical number in a revised fixture. |
| 06 | The phone-only inquiry was rejected before creation. | Use fictional +1 202 555 0116 with the same inquiry content in a revised fixture. |
| 07 | The call was stored for Sunday 2026-01-11. The original design expected Monday 2026-01-12. | Expect Sunday under the pinned CRM calendar. High priority is due the same business day and Friday and Saturday are weekends. |
| 12 | Replay updated the existing archived ID. There was one total record and zero active records. | Require one preserved ID, no duplicate creation and no implicit reactivation. Test reopening separately if required. |

The [v2 changes](../../eval/propflow-approved-v2.tsv) override only these four rows. The original manifest, proposal and rejected attempts remain available. Case 02 matched ID 2 and case 06 created one lead. The other 21 observations matched the original run exactly. The date and archive criteria were approved after observing component behavior. Disclose that history in the final study. These approvals do not supply independent labels. Separate phone development checks use different fictional numbers.

## Evidence and limitations

- **01, 03–05, 09.** The route was rep-only, rotation skipped disabled rep 3, the returning contact kept owner 7, the newest open record received the call and a separate inquiry received a North note. The fixture supplies roster membership, relative creation order and contact records.
- **08, 10.** A STOP reply recorded withdrawal and stopped the active sequence. A supplied city conflict triggered handoff and one escalation row. The fixture supplies the conflict flag. The SQLite table defaults new escalations to open.
- **13.** A competing upsert commits between lookup and insertion. Both calls resolve to lead 1. This deterministic ordering exercises the duplicate handler. PostgreSQL locking and concurrent process isolation remain untested.
- **14, 15.** The test inbox accepts a reminder and withholds acknowledgment. The next preparation sees a pending claim. For the reply replay the fixture records completion, closes and reopens the SQLite ledger, then presents the same completed event. Two deliveries produce one note. The process and fake CRM stay alive. Crash windows before completion remain untested.
- **16, 17, 19, 20.** Phone and mixed-case address withdrawals suppressed reminders. The second inquiry hit the shared daily limit. Withdrawal after sequence creation stopped that sequence and blocked a fresh preparation. A previously authorized message already in transport remains outside this test.
- **21–25.** The observed facts were two active representatives, absent budget fields, no assigned owner, three retained bedrooms after filling a missing city on a matched contact, and one pending internal email claim captured locally. These facts still need proposed answers and independent review. The email claim does not prove external delivery.

## Reproduce locally

Use the [M2 checkout setup](../../README.md#m2-development-workflows) first. The optional dependency group supplies LangGraph because the pinned reply handler imports the qualification module. No model inference is requested.

```powershell
uv sync --locked --python 3.12 --group propflow
uv run --offline --locked --group propflow python -m agentwatch.study.propflow
uv run --offline --locked --group propflow pytest -q tests/test_propflow_study.py
```

Use `--verify <folder>` on the Python command to check a saved directory. Each fresh run writes cases.jsonl and manifest.json beneath the ignored `.agentwatch/studies/` directory. Verification compares case order, hashes and current preparation inputs. Dirty source, missing runtime, timeout or capture error gives exit 2. Rejections remain recorded. Exit 0 indicates completed preparation only.

The adapter uses the pinned PropFlow functions, its FakeOdoo and an isolated SQLite database per operation. SQLite emulates a single alternate consent key and first delivery via delivery count. The parent passes only an operation name in addition to the checkout path. No reviewer labels or expected outcomes are supplied. No live messages or CRM records are created.
