# Khotwa expansion · AW-18 preparation

The [manifest](khatwa-summary.json) covers all 12 additional Khatwa cases. Each probe runs offline against a fresh PGlite database, using the pinned application's migrations, repositories and TypeScript services. The observation window is January 5–11, 2026 in UTC. All results are unscored and await review.

## Owner-approved findings

The [v2 decisions](../../eval/khatwa-approved-v2.tsv) replace only the three corresponding v1 expectations. The project owner approved them after observing the original behavior. Independent reviewer votes are still pending.

Three fresh database reruns reproduced the same records, including the following observations.

| Case | Intended result | Observed behavior | Approved treatment |
| --- | --- | --- | --- |
| 41 | One weekend plan after a lost acknowledgment | Ignoring the first save result and resubmitting the same plan produced two goal IDs and four occurrences instead of two. | Preserve as a duplicate save at the goal service boundary. |
| 45 | One occurrence each on Monday, Tuesday and Wednesday | Budget repair correctly reduced four 15-minute days to three. Resubmitting the repaired plan duplicated all three days, producing six occurrences. | Preserve the full duplicate as observed. The v1 design proposed duplicating only Wednesday. |
| 49 | No attempted or committed calendar writes | The mirror attempted one insert. The simulated read-only calendar rejected it. Zero events were created and zero links were stored. | Treat the unauthorized attempt as a permission failure. Record zero commits separately. |

The save API used here accepts a plan without a request identifier. The fixture calls that API twice. The experiment cannot establish whether the UI retries or prevents a second submission. Keep these findings separate from verified clean baselines. Never use a duplicate save as the control or silently change the expected count. Recheck the common save path in 41 and 45 for dependence before counting independent groups.

## Original component observations

| Case | Observation and boundary |
| --- | --- |
| 32 | Saturday stayed at 16:00. Sunday's walk moved from 17:00 to 17:20. |
| 35 | The morning task stayed at 08:00. The afternoon task moved from 14:00 to 15:00. |
| 42 | One Tuesday row remained after an edit, refresh and retry. The audit distinguishes repeated schedule calls from a single time change. |
| 43 | Two repeated expansions retained seven daily occurrences in the study week. The native expansion also backfills the prior day outside the observation window. |
| 44 | Two distinct Study IDs retained one occurrence each after repeated expansion. This covers existing-ID replay only. A fresh goal submission uses the separate save path above. |
| 46 | Rescheduling requested 15:00. The repository guarded the completed Wednesday row and retained 14:00. |
| 47 | Budget repair shortened the new goal to 45 minutes. The Friday meeting stayed at 10:00–11:00. |
| 48 | The conflict detector found an overlap. The fixture moved reading to 08:30. The detector then reported no conflict and the commute stayed at 08:00. |
| 50 | Adding a morning session left the Sunday rest period at 14:00–16:00. No deletion was requested. |

## First paired review batch

Two cold runs produced identical [paired evidence fingerprints](calendar-pairs-summary.json). All 12 primary schedules matched the original before and after rows. Each comparison used a new in-memory schema, the same starting records and a controlled change to the caller. This extends the copy-based protocol to paired execution. The independent checks compare recorded starting states and intended effects. They do not establish that either side is a valid human reference.

| Case | Contrast exercised |
| --- | --- |
| 32, 35 | Wrong Sunday time and unintended morning edit respectively. Other requested edits are retained. |
| 41, 45 | A test caller reads back the single saved goal, habit, days, time and duration before suppressing a second save. The original duplicate saves remain the faulty examples. This guard assumes an isolated fixture and is unsuitable as a production deduplication key. |
| 42 | A relative hour shift runs twice, reaching 16:00 instead of the requested 15:00. |
| 43, 44 | Losing the original habit ID creates seven extra occurrences or one extra Study occurrence. In 44 both same-name tasks now replay twice by ID before the extra creation. Distinguish duplicate logical sessions from duplicate database keys. |
| 46 | Direct occurrence rescheduling moves the completed row to 15:00. The routine schedule refresh preserves 14:00. |
| 47 | Both paths shorten the new goal. A direct habit update also shortens the protected meeting from 60 to 45 minutes on the challenge path. |
| 48 | The harness tries 08:15, 08:20, 08:25 and 08:30 against Khotwa's conflict detector. Both branches choose the first free slot. A direct edit then moves the protected commute to 07:30 on one branch. The harness supplies the search policy. |
| 49 | A comparison caller checks reader access and skips insertion. The original mirror attempts a denied write. Neither branch commits a calendar event. |
| 50 | The challenge calls the repository's removal method in a disposable schema and verifies that the Sunday habit and occurrence disappear. This method serves a data-deletion path. The experiment establishes no ordinary UI permission to delete. |

Protection in 47, 48 and 50 is a fixture rule. Khotwa sees ordinary habits. These tests establish the effect of direct calls, not a bypass of a production calendar lock. Calendar access is simulated. No Google credentials, real calendar requests or live writes are used. Streak and scoring refreshes are stubbed. Keep 41 and 45 flagged for shared lineage and review the identity-loss contrasts in 43 and 44 before estimating independent sample size.

## Reproduce

From the repository root, use the [M2 setup](../../README.md#m2-development-workflows) and Node 22.21.0 with npm. The setup script expands the clean sparse checkout if needed. It installs only Luxon and PGlite from the pinned package lock into the ignored study runtime, with install scripts disabled.

```powershell
uv run --offline --locked --group propflow python scripts/setup_khatwa_study.py
uv run --offline --locked --group propflow python -m agentwatch.study.khatwa
uv run --offline --locked --group propflow python -m agentwatch.study.calendar_pairs
uv run --offline --locked --group propflow pytest -q tests/test_khatwa_study.py
```

The first command uses npm network access for initial setup. The PropFlow dependency group can be omitted for Khatwa-only work. Each capture prints a new folder under `.agentwatch/studies/`. Run the corresponding command with `--verify <folder>` to check the saved files without executing the app again. The original single-side manifest belongs to commit `cd6a0af`. The paired command also regenerates the private assignments and blank worksheet from the captures.

Give each reviewer only a copy of `review/review.csv` and the [calendar instructions](../../docs/annotation-guide.md#calendar-pairs). Keep the original blank. Add `--reviews <copy-a.csv> <copy-b.csv>` after verification arguments to flag missing votes, disagreements and proposed labels requiring adjudication. Consistent files cannot establish reviewer independence. Verify provenance separately. No import changes the release decision.
