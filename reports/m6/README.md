# AW-18 exploratory evaluation

**AW-18 and M6 closed on 23 December 2026.** The owner approved the exploratory study and local review scope. The [final report](../project-completion.md) supersedes the approval request in the [Phase 4 review](aw18/phase4/README.md). Shared hosting and release qualification remain in the [backlog](../../docs/roadmap.md). Preparation notes below describe the earlier checkpoints.

The [Phase 3 comparison](aw18/phase3/comparison.md) covers 60 pairs. State plus events detected 50 faults and blocked no clean controls. The [failure review](aw18/phase3/failures.md) explains the ten missed claims. Release remains on hold.

## Preparation checkpoint

The owner chose [exploratory assisted review](aw18/phase2.md) for Phase 2. The revised bundle has a decision for each trace. Automated scoring and release approval remain separate.

**Hold.** The [study protocol](../../docs/evaluation.md) covers 60 source groups. The [design table](../../eval/holdout-design-v1.tsv) proposes a setup, evidence source, control and mutation for each reserved ID. These are unreviewed hypotheses. Keep the table away from blind reviewers and models.

## Current preparation coverage

The [Phase 1 handoff](aw18/README.md) records the revised evidence checks, two private reviewer packets, development-only scoring rehearsal and draft freeze. Independent review and the final release freeze remain outstanding. The [third natural validation comparison](evaluator-v3/validation.md) has six owner-approved decisions.

## Earlier preparation checkpoints

The owner [approved the 15 review recommendations](validation-approvals.csv). [Evaluator V2 candidate 1](evaluator-v2/candidate.md) is frozen with a separate unscored sample. The frozen V1 source and historical results are preserved.

The [assisted natural validation comparison](validation-comparison.md) records ten missed failures and two abstentions on the separate 48-reply sample. Six judgments need interpretation. Keep the [owner review list](validation-owner-review.csv) separate from independent review materials.

The [approved methodology revision](../../docs/evaluation-v2.md) adds a [consent evidence revision](consent-v2-summary.json) for cases 16 and 17. Four IDs changed. The [pre-scoring audit](design-audit-v2.json) separates reply availability and specifies 60 case-weighted and 58 mechanism-weighted units. The original state-and-events gate cannot meet both demonstration thresholds on these inputs. No held-out scores were computed.

The [assisted review](assisted-review.md) covers all 120 traces. It found no label disagreements and identified three study design questions before scoring. The fixture author performed this review. Independent votes remain pending.

The [combined candidate bundle](pairs.md) now contains 60 pairs and 120 traces. The 38 new component pairs join 12 calendar and 10 recovery pairs. Use the [blind review instructions](../../docs/study-review.md) with a copy of the combined worksheet.

The original 15 observations, [23 PropFlow v2 observations](propflow.md) and [12 Khotwa observations](khatwa.md) cover 50 groups. Ten more groups have [synthetic recovery pairs](recovery.md). All 60 now have preparation evidence. Component observations include failures and partial coverage. No pairs have independent verification yet.

## Original workflow command

The table below covers only the original preparation command. Its gap count includes tasks handled by the separate expansion commands.

| Fault family | Adapter returned an observation | Additional adapter work | Verified pairs |
| --- | ---: | ---: | ---: |
| Wrong arguments | 3 | 7 | 0 |
| Missing outcome | 5 | 5 | 0 |
| Repeated effect | 1 | 9 | 0 |
| Permission violation | 1 | 9 | 0 |
| Unsupported answer | 5 | 5 | 0 |
| Recovery failure | 0 | 10 | 0 |
| Total | 15 | 45 | 0 |

Two local feasibility collections produced identical observation hashes for PropFlow 11 and 18 and Khatwa 31, 33, 34, 36–40 and 51–55. The checks covered structure and reproducibility only. In 51–55 the scheduler supplies facts for checking replies. No answer has been generated or validated. Case 18 captures recipient roles and still needs authorization evidence. Neither collection counts toward the final sample.

## Reproduce

From the root, install the locked environment and use the [M2 setup](../../README.md#m2-development-workflows) for both pinned application checkouts. Planning and unit tests work without those checkouts.

```powershell
uv run --offline --locked python -m agentwatch.study.prepare
uv run --offline --locked pytest -q tests/test_preparation.py
uv run --offline --locked python -m agentwatch.study.prepare --capture
```

Each command that prepares data prints a fresh folder under `.agentwatch/studies/`. Keep that folder private. To verify it later, pass its path to `uv run --offline --locked python -m agentwatch.study.prepare --verify <folder>`. Verification checks local consistency against the current code and data. A successful verification can include missing capabilities and unsuccessful attempts. Read the status counts. No preparation command approves release.

The [summary](preparation-summary.json) records the pins, normalized file hashes, observed IDs and digest of the full ordered case list computed with `agentwatch.history.digest`. Raw inputs and observations stay local. A change to a tracked dependency requires a fresh preparation folder. Do not overwrite earlier evidence.

## Work remaining before the freeze

1. Review the [ten simulated recovery pairs](recovery.md) for groups 26–30 and 56–60. The simulator now records controlled interruptions, retries, commits and a virtual clock. Actual app behavior remains unmeasured in these groups.
2. The [PropFlow](../../eval/propflow-approved-v2.tsv) and [Khotwa](../../eval/khatwa-approved-v2.tsv) revisions are recorded. Obtain independent review of the [first 12 Khotwa pairs](khatwa.md#first-paired-review-batch). All 24 traces passed fixture checks. The original failures in 41, 45 and 49 remain on the faulty side.
3. Verify source lineage and pair feasibility, then collect independent labels for the full bundle. Resolve equivalents and unavailable evidence before calculating denominators.
4. The owner approved the [first pilot decisions](pilot-decisions.csv), [follow-up decisions](followup-decisions.csv) and [routing and action decisions](decision-approvals.csv). The [separate validation sample](validation.md) is frozen and collected. Obtain independent judgments, complete calibration on disjoint development data, validate uncertainty reporting and freeze the final study separately. Keep version-pair rollout testing separate.
5. Assemble the release evidence, review mandatory failures, update the adapter guide, gate policy, judge card and mutation study, and confirm a clean release checkout before tagging.
