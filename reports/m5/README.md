# Duplicate-delivery experiment

[Approved replay](approved/comparison.md) · [Metrics](approved/summary.json) · [Paired trial evidence](approved/results.jsonl) · [Owner decisions](reviews.json)

The owner approved all four delivery patterns. The [original experiment](experiment/comparison.md) preserves their pending status at generation time. The approved replay exported four distinct [development fixtures](../../fixtures/crm/reviewed/). All four returned exit 1 against the duplicate variant and exit 0 against the clean variant. The [regression tests](../../tests/test_reviewed_crm.py) verify that each file matches its approval and that per-inquiry checks catch misassigned effects even when totals are correct.

A and B are distinct synthetic inquiries. Repeated letters indicate redelivery. The starting case AA produced lead-1 and lead-2. The [original candidate trace](../m3/duplicate/cases.jsonl) records both writes in events candidate-crm-duplicate-01-1-3 and candidate-crm-duplicate-01-1-7.

| Delivery order | Source | Expected leads | Email cap | Buggy leads | Corrected leads |
| --- | --- | ---: | ---: | ---: | ---: |
| AAA | Both | 1 | 1 | 3 | 1 |
| AAB | Both | 2 | 2 | 3 | 2 |
| ABA | Model | 2 | 2 | 3 | 2 |
| AAAA | Template | 1 | 1 | 4 | 1 |

The model proposed an interleaved retry. The template extended the consecutive retry sequence. Each method had three slots, two executions per slot, seed 17 and limits of eight calls and 30 seconds per execution. Both reproduced one known fault group with two redundant reproductions. Each produced 0 additional groups per 100 generated cases. The normalized rate for known groups is 33.3 per 100 based on just 1/3. This tiny experiment cannot establish superiority.

## Rejected suggestions and protocol changes

| Stage | Generated | Rejected | Reason |
| --- | ---: | ---: | --- |
| [Initial model pilot](pilot.json) | 3 | 3 | Three unsupported causes |
| [Clarified diagnosis pilot](pilot-2.json) | 3 | 3 | Two unsupported causes and one invalid assertion |
| [Final model batch](generation.json) | 3 | 0 | The runner supplied the evidence and cause. Qwen proposed patterns and expected counts. |
| Template batch | 3 | 0 | Fixed patterns selected before the first model call |

The final experiment compares equal execution budgets. The failed pilots used additional inference and no target executions. Across all model attempts, 6/9 suggestions were rejected and 3/9 ran. No additional fault emerged. The model ran locally with zero paid provider charges. Human review time and local compute cost were not measured. The evidence is diagnostic and the release gate remains unchanged.
