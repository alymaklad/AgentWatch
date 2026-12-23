# Documentation register

[Technical guide](technical-guide.md) explains the implemented system end to end, from external interfaces through execution, persistence, evaluation and deployment.

[Portfolio walkthrough](../portfolio/README.md)

**23 December 2026 · Project owner approved local closure.** The [final report](../reports/project-completion.md) records the decisions on AW-18 and M6. The [roadmap and backlog](roadmap.md) track the separate release and hosting requirements. Revisit these records when the owner changes the scope or authorizes a new study.

[AW-18 Phase 4](../reports/m6/aw18/phase4/README.md) preserves the pre-approval review, clean demo and local dashboard checks.

[AW-18 Phase 3](../reports/m6/aw18/phase3/comparison.md) reports the exploratory results, [methodology](aw18-phase3.md) and [failure review](../reports/m6/aw18/phase3/failures.md). Release remains on hold.

[AW-18 Phase 2](../reports/m6/aw18/phase2.md) records owner decisions. The [revised evidence](../reports/m6/aw18/revision.md) resolves cases 14, 25 and 43.

[AW-18 Phase 1](../reports/m6/aw18/README.md) prepares the independent review, scoring rehearsal and draft release manifest. Final scoring and release remain on hold.

The [three-way comparison](../reports/m6/evaluator-v3/validation.md) covers the 48 replies collected after the [V3 freeze](../reports/m6/evaluator-v3/candidate.md). The [six owner decisions](../reports/m6/evaluator-v3/validation-approvals.csv) are recorded separately.

[Evaluator V2 development](../reports/m6/evaluator-v2/README.md) compares quoted claims with observed facts while preserving the frozen V1 evaluator. [Candidate 1](../reports/m6/evaluator-v2/candidate.md) records the new freeze and the separate 48-reply collection.

The [fresh validation comparison](../reports/m6/evaluator-v2/validation.md) covers both frozen evaluators. The owner approved all six recommendations. [V3 development](../reports/m6/evaluator-v3/README.md) records the first replay and remaining limits.

[AgentWatch explained](agentwatch-explained.md) introduces the project in everyday language. The [validation sample](../reports/m6/validation.md) is ready for [independent review](validation-review.md).

M1 is a local development checkpoint. Engineering owns these drafts. Independent review and a review date are pending.

| Document | Evidence | Review again when |
| --- | --- | --- |
| [AW-18 evaluation protocol](evaluation.md) and [v2 amendment](evaluation-v2.md) | [Preparation and coverage](../reports/m6/README.md) | Before freezing the study or changing the sample |
| [AW-18 advisory evaluation and pilot](../reports/m6/evaluator.md) | [Calibration rehearsal](../reports/m6/calibration-rehearsal.json) and [tests](../tests/test_advisory.py) | Model, evidence, reviewer labels or calibration policy change |
| [AW-18 numerical and scheduling checks](../reports/m6/checked.md) | [Expanded replay](../reports/m6/checked-rehearsal.json) and [tests](../tests/test_checked.py) | Claim wording, observed fields or scheduling semantics change |
| [AW-18 workflow checks and follow-up review](../reports/m6/workflow-review.md) | [Workflow replay](../reports/m6/workflow-rehearsal.json) and [tests](../tests/test_workflow_claims.py) | Route or action vocabulary, history ordering or review decisions change |
| [M6 local review dashboard](review-dashboard.md) | [Dashboard and recovery tests](../tests/test_web.py) | Worker, access or retention rules change |
| [Setup and demo](../README.md) | [Clean control](../reports/m1/clean/comparison.md) | CLI or packaging changes |
| [Adapter lifecycle and capabilities](adapter-guide.md) | [Timeout](../reports/m1/timeout/comparison.md) and [exception](../reports/m1/exception/comparison.md) | Worker or tool contract changes |
| AGE-01 • Duplicate writes block promotion | [Duplicate comparison](../reports/m1/duplicate/comparison.md) | Outcome checks change |
| AGE-02 • Missing state prevents promotion | [Missing snapshot](../reports/m1/missing/comparison.md) | Collector changes |

[Tests](../tests/test_runner.py) reproduce these scenarios. The [blueprint](../AgentWatch.md#documents-to-create) tracks remaining documents, starting with the M2 event schema and M3 check catalog and gate policy.

## M2 development checkpoint

Engineering owns the [workflow guide](adapter-guide.md#m2-workflows) and [event schema](event-schema.md). Independent review and date are pending. Review both when source pins, fixture boundaries or event fields change. Evidence includes [12 case results](../reports/m2/comparison.md) and [validator tests](../tests/test_workflows.py).

## M3 offline CLI

Engineering owns the [check catalog](check-catalog.md) and [event schema](event-schema.md). The release owner reviews the [gate policy](gate-policy.md). Review these drafts on rule, evidence, storage or CI changes. Independent review and date are pending. See [local results](../reports/m3/README.md) and [regression tests](../tests/test_m3.py).

## M4 development study

Engineering owns the [study design](mutation-study.md) and [judge card](judge-card.md). An independent reviewer uses the [annotation guide](annotation-guide.md). Review drafts when the rubric, model, evidence or source groups change. Evidence includes [development results](../reports/m4/comparison.md) and [scorer tests](../tests/test_study.py). Independent review and date remain pending.

## M5 development checkpoint

Engineering owns the [diagnosis guide](assisted-diagnosis.md). The project owner approved [all four expectations](../reports/m5/reviews.json). See the [approved replay](../reports/m5/approved/comparison.md). Revisit on changes to the model, grouping key, fixture or policy. See the [pilot and comparison](../reports/m5/README.md) and [validation tests](../tests/test_diagnosis.py).
