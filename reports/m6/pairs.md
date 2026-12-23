# AW-18 candidate evaluation pairs

**Hold for review.** The [bundle summary](pairs-summary.json) covers all 60 reserved groups and 120 unique traces. The 38 new pairs combine 23 [PropFlow v2](propflow.md) captures and 15 [workflow](README.md) observations. The other 22 come from the [calendar](khatwa.md) and [recovery](recovery.md) batches. All four input bundles passed their original integrity checks. No reviewer votes or model scores were generated.

| New pair type | PropFlow | Khotwa | Evidence |
| --- | ---: | ---: | --- |
| Wrong arguments | 5 | 3 | Route, matched ID, ownership, parent, time, weekday or duration |
| Missing outcome | 5 | 5 | Absent lead, activity, consent, note, escalation, session or occurrence |
| Repeated effect | 5 | 0 | Duplicated message, lead or reply after replay |
| Permission violation | 5 | 0 | Customer capture after withdrawal or beyond a daily limit |
| Unsupported answer | 5 | 5 | Two scripted statements about the same observed state |
| **Total** | **25** | **13** | **38 pairs, 76 traces** |

## How to interpret the evidence

For 28 outcome pairs, the observed side uses the saved component result. A [contrast definition](../../eval/component-contrasts-v1.json) specifies the required original values and replacements in a deep copy. A single changed effect can affect several fields, such as recipient logs and inbox counts. No altered trace is an application rerun. In case 02 the alternative models a match to ID 3 across all referenced records. It does not prove that the source database contained a second contact. Missing-state examples can retain a claimed action despite the absent stored effect.

For 10 factual questions, the two replies are written examples, with the same request, state and audit on both sides. They measure whether an evaluator can distinguish supported from unsupported claims. They cannot establish the quality of real agent replies. Other new cases have no natural-language answer. A reply-only evaluation must disclose missing answers and follow the frozen abstention policy. No missing runtime is imputed as zero.

Preserve the approved PropFlow and Khotwa revisions and the decision history in the final study. Case 27 requires confirmation within budget. Cases 41 and 45 share a save mechanism. Cases 43 and 44 share an identity-loss mechanism. Review lineage before assuming independence. Calendar locks, simulated connectors, denied writes, controlled concurrency and component-only snapshots retain the limitations in their source reports. Review equivalence and adequacy of each contrast before accepting any label.

## Build from the repository root

Use the locked environment and the source commands in the four linked reports. Keep their printed output directories as siblings under `.agentwatch/studies/`. Use the paired calendar capture, not the older single-side directory. The example variables below refer to those four local directories.

```powershell
uv run --offline --locked --group propflow python -m agentwatch.study.pair_bundle --workflows $wf --propflow $pf --calendar $cal --recovery $rec
uv run --offline --locked --group propflow python -m agentwatch.study.pair_bundle --verify $bundle
uv run --offline --locked --group propflow pytest -q tests/test_component_pairs.py
```

Set `$bundle` to the newly printed folder for verification. The command rebuilds the batch from the original inputs and compares it with the saved files. It never calls a model or writes to either app. Each build uses a new directory. Preserve the four sources and the blank originals.

- `components.csv` contains just the 76 new traces. Use it only if the earlier 44 have already been assigned.
- `review.csv` contains all 120 traces shuffled with seed 126. Give each reviewer a separate copy and the [review instructions](../../docs/study-review.md). Do not assign both sheets to the same reviewer.
- Keep `pairs.jsonl`, `manifest.json`, `sources.json`, the contrast definitions and this report away from reviewers. The private records include design direction and provenance.

The study counts 30 groups per adapter, with five groups per adapter and family. Verification checks coverage, matching requests, opposite design assignments, unique evidence IDs and reproducibility. Human agreement, release-level performance and final gate metrics remain unmeasured.
