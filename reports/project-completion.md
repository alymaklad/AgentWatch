# AgentWatch final project completion report

**23 December 2026 · Owner-approved closure · Production release on hold**

AgentWatch is complete as a local tool for testing and investigating AI agent behavior. It runs repeatable scenarios, compares what agents said with what they did and shows why a change passed, failed or lacked evidence. A reviewer can inspect the sequence of actions and save a separate judgment.

## Closure decision

| Item | Owner decision | Boundary |
| --- | --- | --- |
| AW-18 | Closed as a completed exploratory evaluation. The original detection target was missed. | The findings stand. Independent validation and release qualification remain open. |
| M6 | Closed as a local review milestone, including AW-16, AW-17 and AW-18. | Shared hosting and production operation remain deferred. |

This decision supersedes the pending approval request in the [Phase 4 review](m6/aw18/phase4/README.md). That review remains unchanged inside the verified evidence package. The owner accepted the revised scope and the documented shortfall. No threshold changed, no new release tag was created and no deployment was approved.

## What was delivered

| Milestone | Outcome and evidence |
| --- | --- |
| M1 · Offline runner | A [synthetic customer inquiry](m1/duplicate/comparison.md) demonstrates why two identical success replies can hide different outcomes. The runner checks a separate record of writes. |
| M2 · Application adapters | [Twelve development cases](m2/comparison.md) passed across pinned PropFlow and Khotwa components with fictional inputs. They exercise selected workflows in isolation. |
| M3 · History and regression checks | [Saved comparisons](m3/README.md) show regressions, recoveries and missing observations. The CLI preserves history and resumes compatible runs. The repository includes an [offline CI workflow](../.github/workflows/offline.yml). |
| M4 · Evaluation development | [Twenty-four development traces](m4/comparison.md) exposed differences between state checks, event checks and model judgments. The development hybrid caught 12/12 faults and blocked one correct control. Independent calibration remains open. |
| M5 · Assisted diagnosis | [Four owner-approved regression cases](m5/README.md) failed on the duplicate implementation and passed on the corrected one. Both model and template suggestions reproduced the same known fault family. Neither found another one. |
| M6 · Review and study | The [local dashboard](../docs/review-dashboard.md) supports roles, queued jobs, history, paired timelines, review decisions, cancellation and retention. A worker interruption test verified that an expired worker could not replace a newer result. The CLI still runs offline. |

## What the final study found

Each of 60 fictional scenarios had a correct and a faulty trace. PropFlow and Khotwa contributed 30 scenarios each. The reference judgments came from one AI-assisted review with prior exposure to the design. The owner resolved ambiguities. Six revised traces were reviewed again before freezing the comparison. All 60 pairs remained in the analysis.

| Method | Faults caught | Faults passed | False alarms | Undecided across 120 traces |
| --- | ---: | ---: | ---: | ---: |
| Reply alone | 4/60 | 13 | 1/60 | 86 |
| Stored state | 47/60 | 13 | 0/60 | 0 |
| Stored state and events | **50/60** | **10** | **0/60** | **0** |

**Event history exposed three failures that the final records concealed.** A reminder reached the test inbox twice, a caller timed out after a successful write and a reader attempted a forbidden calendar insertion. Detection rose from 78.3% to 83.3%. The paired 95% interval for that five-point gain ran from zero to 11.7 percentage points. Its size on new tasks is uncertain.

The combined checks caught all ten permission violations and blocked none of the 60 correct examples. They missed ten unsupported answers, leaving a shortfall of four against the required 54 detections. For example, a receipt confirmed email while the answer claimed SMS. The stored record and events were identical for both answers. Under the limit of three false alarms a method that ignores replies could catch at most 53 faults on this design.

The reply judge had no text for 80 traces and declined six others. Its pooled result largely reflects that lack of evidence. All available answers were scripted. The [separate natural-reply study](m6/evaluator-v3/validation.md) evaluated V1–V3 on different material. The final study kept the hybrid disabled because independent calibration was unavailable. The results cannot establish a production failure rate, the accuracy of a whole-release decision or the safety of live delivery.

## Verification and handoff

The [clean-checkout demo](m6/aw18/phase4/demo.json) produced the same reply, “Registered.”, for three different outcomes. Two leads triggered a block (exit 1), one lead passed (exit 0) and a missing snapshot produced an incomplete result (exit 2). Missing evidence could not produce a pass.

The prepared workspace passed all 226 tests. A clean checkout passed 213 and skipped 13 requiring private captures or pinned applications. The 120 recorded decisions reproduced without another model run. The original attempt took 77.031 seconds with zero paid provider spend. Local compute cost and instrumentation overhead remain unmeasured.

| Record | Where to verify |
| --- | --- |
| Review protocol and pre-run freeze | [Methodology](../docs/aw18-phase3.md) and [manifest](m6/aw18/phase3/manifest.json) at `2b2bef2` |
| Results and exceptions | [Comparison](m6/aw18/phase3/comparison.md), [metrics](m6/aw18/phase3/metrics.json) and [failure investigation](m6/aw18/phase3/failures.md) at `1534345` |
| Demo and packaging | [Clean run](m6/aw18/phase4/demo.json) at `99280ba` and [package procedure](m6/aw18/phase4/README.md#evidence-package) at `5322cce` |
| Current scope and remaining work | [Original roadmap](../AgentWatch.md#implementation-milestones) and [consolidated backlog](../docs/roadmap.md) |

After [local setup](../README.md#run-from-the-repository-root), the following commands check the published comparison and dashboard, then create or verify the original eight-document study archive. The archive predates this approval. Keep this report alongside it.

```powershell
uv run --offline --locked pytest -q tests/test_aw18_results.py tests/test_web.py
uv run --offline --locked python -m scripts.aw18_bundle
```

Use the current project on a trusted local computer. Keep the exposed study for reproducibility. Future release work starts with independent review and new evaluation material. The [backlog](../docs/roadmap.md) also separates shared hosting, release-level comparisons, operating cost and optional integrations. No further decision is needed to close the local project.
