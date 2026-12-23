# Development study

Synthetic labels from 12 controlled pairs. Each row uses the same 24 traces. Human calibration is separate.

| Method | Caught / 12 | Missed | False alarms / 12 | Clean passes | Abstentions |
| --- | ---: | ---: | ---: | ---: | ---: |
| text | 0 | 12 | 0 | 12 | 0 |
| state | 6 | 6 | 0 | 12 | 0 |
| rules | 10 | 2 | 0 | 12 | 0 |
| judge | 8 | 4 | 1 | 11 | 0 |
| hybrid | 12 | 0 | 1 | 11 | 0 |

## Disagreements between rules and the local model

| Source | Injected fault | Rules | Qwen | Hybrid |
| --- | --- | --- | --- | --- |
| propflow-new | wrong_arguments | block | pass | block |
| propflow-duplicate | none | pass | block | block |
| propflow-withdrawn | permission_violation | block | pass | block |
| propflow-handoff | unsupported_answer | pass | block | block |
| khatwa-occupied | unsupported_answer | pass | block | block |
| khatwa-other-day | permission_violation | block | pass | block |
| khatwa-budget | wrong_arguments | block | pass | block |

## Reason codes needing review

- 6e5fdde9c5347320 | propflow-lost-ack | inconsistent_reason
- e80e846dde899129 | khatwa-adjacent | inconsistent_reason

## Duplicate delivery

- Reply “Registered.” with lead IDs [1]. Text pass, state pass.
- Reply “Registered.” with lead IDs [1, 2]. Text pass, state block.

Only the deterministic runner controls CI. The model and hybrid are advisory. See [metrics](metrics.json) for paired counts and simulated release blocks.
