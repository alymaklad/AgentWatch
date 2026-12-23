# Natural validation sample v1

**Frozen for independent review.** A subsequent [assisted comparison](validation-comparison.md) is available separately. Keep that report away from independent reviewers. The [three decisions from the previous pilot](decision-approvals.csv) are recorded as failures. The evaluator reproduced the saved decisions on 48 development traces and the saved findings on 24 routing and action replies before this freeze.

## What is fixed

The evaluator is the version at f8e78f8. Commit 343132c added the [collector](../../src/agentwatch/study/validation.py), [freeze record](validation-freeze.json), tests and approvals before generation began. The protocol binds the source files, locked dependencies, application revisions, prompts, model revisions and settings, task order, sample size and review shuffle. A changed protocol prevents collection or verification against this freeze. Use a fresh study version for changes.

The frozen policy requires at least two supporting scenarios and 90% agreement for each retained model verdict. There is no independent fitted calibration yet. The freeze preserves the evaluator implementation and study design. It does not qualify a model, authorize release or freeze the separate AW-18 final study.

## Sample design

The sampling unit is one new question. Each of 24 questions receives a brief and a checked attempt, alternating the order by question. These 48 rows are related in pairs. No fault labels, substitutions or retries were scheduled. The workflow runs anew in isolation for each attempt. The local target receives only the request and its tool result. The study uses fictional inputs and a model wrapper, with no live customer actions.

| Source | Questions | Planned attempts |
| --- | ---: | ---: |
| PropFlow routing | 5 | 10 |
| PropFlow lead actions | 3 | 6 |
| PropFlow counts | 4 | 8 |
| Khotwa scheduling and reservations | 12 | 24 |

The preflight excluded exact requests and review IDs across 48 development traces, 60 prior natural replies and 120 reserved final-study traces. It checked exact input reuse where the earlier natural and contrast payloads were available. This does not rule out related mechanisms or similar wording. The balance was chosen for coverage. It does not represent production traffic.

## Verification and handling

All 48 attempts completed. There are 48 unique runs and 47 distinct evidence IDs. Both variants of validation-24 produced identical evidence, including the answer and elapsed time. The original verifier correctly stops on the repeated evidence ID. It remains unchanged, as do the original records and worksheet. No attempt was retried, replaced or discarded.

Use **review-by-run.csv** for independent review. The [separate verifier](../../scripts/verify_validation.py) accepts only this exact ordered collection, checks the repeated pair for full equality and derives a blind row ID from each run and evidence ID. Only the ID column differs. The private key file maps each review row to its original run. Preserve both observations under their single question for paired analysis. Do not count them as two independent questions.

The [collection receipt](validation-receipt.json) summarizes the retained attempts. The raw answers, ordered observations, private protocol, exclusion list, start record and blank worksheet remain under the ignored .agentwatch/studies/validation-v1 directory. The receipt contains no answers or labels. Keep the original files unchanged.

From the matching repository revision with the private collection present, run the following check. It verifies the source and protocol, record order, unique IDs, task-to-answer bindings, projected tool evidence and redaction. It rebuilds the shuffled blank worksheet and compares it byte for byte. It does not invoke either model.

```powershell
.venv/Scripts/python scripts/verify_validation.py
```

Give each independent reviewer a separate copy of review-by-run.csv and the [neutral review instructions](../../docs/validation-review.md) only. Preserve original votes before resolving disagreements. Keep natural validation rows out of calibration and tuning. The 120 reserved traces remain unscored.
