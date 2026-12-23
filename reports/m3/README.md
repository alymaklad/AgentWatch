# Local release drill

Two repeats of the same synthetic inquiry per run, on Windows with Python 3.12. No provider calls. Repeats verify determinism and do not establish an independent sample size.

| Run | Exit | Observed result |
| --- | --- | --- |
| Initial clean control | 0 | Both repeats stable |
| [Duplicate](duplicate/comparison.md) | 1 | Both repeats recorded lead-1 and lead-2 |
| [Missing evidence](missing/comparison.md) | 2 | Both candidate snapshots absent |
| [Clean rerun](fixed/comparison.md) | 0 | Both repeats stable |
| [Broken vs fixed](recovery/comparison.md) | 0 | Two recoveries |
| [Broken vs missing](mixed/comparison.md) | 2 | Missing evidence and duplicate IDs both visible |

The four evaluations produced 16 attempts across both roles. Resuming the clean rerun preserved that count. A separate PropFlow and Khatwa suite passed all 12 cases and retained 12 attempts after resume. The hosted workflow and upload were not run. See the [reproduction commands](../../README.md#m3-history-and-comparisons).
