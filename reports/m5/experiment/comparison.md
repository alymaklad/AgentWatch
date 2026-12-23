# Duplicate delivery investigation

Suspected cause: repeated delivery creates a second lead.
Evidence: candidate-crm-duplicate-01-1-3, candidate-crm-duplicate-01-1-7

| Method | Pattern | Buggy | Corrected | Review |
| --- | --- | --- | --- | --- |
| model | AAA | block | pass | pending |
| model | AAB | block | pass | pending |
| model | ABA | block | pass | pending |
| template | AAA | block | pass | pending |
| template | AAB | block | pass | pending |
| template | AAAA | block | pass | pending |

Each method has three slots with the same seed, tool limit and deadline.
Only reviewed expectations can enter the development regression suite.
- model | Distinct fault groups reproduced: 1 of 3 proposals. Additional groups: 0.
- template | Distinct fault groups reproduced: 1 of 3 proposals. Additional groups: 0.

Distinct scenarios: 4. Reviewed fixtures exported: 0.
