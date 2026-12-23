# AW-18 and M6 closure review

**Decision requested.** Accept AW-18 as a completed exploratory study with a missed target and M6 as a local review milestone. Track hosting and release qualification separately. Until the owner accepts that scope, the original milestones remain open. Release stays on hold either way. No release tag was created.

## What the study establishes

On 60 controlled pairs, state plus event checks detected 50 faults, four short of the required 54. They blocked no correct controls out of 60 and caught all ten permission faults. Events added three detections over inspecting stored records alone. The estimated gain was five percentage points with a 95% paired interval from zero to 11.7 points. These data support inspecting events when final records conceal retries, timeouts or prohibited attempts. The gain on unfamiliar tasks remains uncertain.

Every miss was a false claim about an otherwise correct result. The operational checks could see no difference between the two sides of those ten pairs. Under the three-false-alarm budget they could detect at most 53 faults. The target stays unchanged. A separate reply judge caught four false claims and also blocked a correct answer. It had no answer to inspect on 80 traces. No natural replies or independently calibrated hybrid were tested here.

The same assistant helped design and review the evidence. The owner resolved the initial ambiguities. Six traces were replaced and rechecked before scoring. No groups were removed. All scores are exploratory. See the [method](../../../../docs/aw18-phase3.md), [results](../phase3/comparison.md) and [review of misses and permission checks](../phase3/failures.md).

## Milestone evidence

| Original work | Verified outcome | Remaining limitation |
| --- | --- | --- |
| AW-16 review interface | FastAPI dashboard, comparison history, paired timelines, review form, role controls and one queued worker | Trusted local computer only. Default local clients have owner privileges. |
| AW-17 recovery | Workspace and role checks, cancellation, redaction, expiry and interrupted-worker recovery passed. The retried block survived a stale pass. | SQLite and simulated expiry. Retention removes report contents and reviews after 30 days. Metadata and backups require separate handling. |
| AW-18 evaluation | Exploratory freeze at `2b2bef2`, one 120-trace attempt, all mandatory failures examined, results committed at `1534345` | No independent votes, human calibration or release freeze. The detection threshold failed. |
| AW-18 demonstration | Fresh checkout, local CLI outcomes and published-results verification reproduced | This measures three synthetic examples. It cannot estimate whole-release error rates. |

The [adapter guide](../../../../docs/adapter-guide.md), [judge card](../../../../docs/judge-card.md) and [mutation study](../../../../docs/mutation-study.md) describe the study scope. The [gate policy](../../../../docs/gate-policy.md) remains frozen. The [dashboard guide](../../../../docs/review-dashboard.md) describes the local trust boundary.

## Clean-checkout demonstration

The initial clone reproduced the CLI outcomes. The direct pytest command could not import repository scripts there. Running through Python worked. A small pytest configuration added the repository root to the test import path. A second local clone of `99280ba` started without a virtual environment, private evidence or application checkouts. Both clones used cached locked dependencies offline. The second clone stayed clean. See [the three run records](demo.json).

| Candidate | Reply | Observed leads | Exit |
| --- | --- | --- | --- |
| Duplicate | Registered. | 2 | 1, block |
| Corrected | Registered. | 1 | 0, pass |
| Missing observation | Registered. | Unknown | 2, incomplete |

Run from a fresh repository checkout using Python 3.12 and uv. The offline sync needs a populated dependency cache. Use the normal locked setup on first installation. Run each candidate separately because the duplicate and missing examples intentionally exit with nonzero codes.

```powershell
uv sync --offline --locked --python 3.12
uv run --offline --locked agentwatch --candidate duplicate
uv run --offline --locked agentwatch --candidate clean
uv run --offline --locked agentwatch --candidate missing
uv run --offline --locked pytest -q tests/test_web.py tests/test_aw18_results.py
```

The five dashboard tests and the published-results check passed. The clean suite passed 213 tests and skipped 13 requiring private evidence or pinned applications. All 226 passed in the prepared workspace. Replaying the private journal verified 120 decisions without new inference.

## Evidence package

From the repository root run `uv run --offline --locked python -m scripts.aw18_bundle`. It creates or verifies `.agentwatch/aw18-exploratory.zip`. The archive contains this review, the demo record, the Phase 3 protocol and the five study files. [Manifest](../phase3/manifest.json), [per-trace decisions](../phase3/cases.jsonl) and [metrics](../phase3/metrics.json) accompany the comparison and failure review. SHA256SUMS.txt lists checksums for the eight documents.

Use the repository for code and background links. The archive excludes private captures, reference worksheets, owner notes and raw model output. It records the hardware and local server version. The ZIP is a study record, with no deployment approval.

## Work that stays open

1. For release qualification, arrange independent review and separate calibration, then freeze a fresh sample before testing a method that checks claims against evidence. Keep these exposed cases for regression checks. Avoid tuning toward the published score.
2. Test clean and regressed version pairs with harmless wording and tool-order changes. Measure blocked releases separately from individual false alarms. Measure paired 95th-percentile runtime and spend with instrumentation enabled and disabled. The study clock did not resolve individual rule timings. Verify event completeness against independent instrumentation.
3. Before shared hosting, verify authenticated deployment, workspace boundaries, retention and recovery in the intended environment. Keep the current server on loopback. Recheck mandatory failures and the original thresholds before considering a release tag.
