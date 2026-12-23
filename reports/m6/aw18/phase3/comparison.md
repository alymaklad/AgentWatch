# AW-18 Phase 3 · Exploratory results

**Hold release.** Adding event history caught three failures that the final state concealed. The combined checks detected all 50 operational faults, including all ten permission violations, and missed every incorrect scripted answer. They fell four detections short of the 54 required. No correct control was blocked.

The [pre-run record](manifest.json) was committed at `2b2bef2` before scoring. The [methodology](../../../../docs/aw18-phase3.md) describes the single AI-assisted review, owner rulings and [six revised traces](../revision.md). The same assistant helped design the examples. This is a controlled comparison with prior exposure, without independent validation. It cannot estimate either application's real failure rate.

## What each method could see

State checks inspect the recorded outcome against a task-specific requirement. Rules also inspect attempts, receipts, permissions and timing where relevant. The local reply judge saw only the request and answer. Each cell below shows **faults detected / faults available**. A missing or inconclusive answer earns no detection.

| Evidence | State | State plus events | Reply only |
| --- | ---: | ---: | ---: |
| No reply | 38/40 | 40/40 | 0/40, all undecided |
| Same completion message on both sides | 9/10 | 10/10 | 0/10, three undecided |
| Different scripted claims | 0/10 | 0/10 | 4/10, one false alarm among ten controls |

In the first two rows the control and fault have identical inputs for the reply judge. In the last row they have identical inputs for the two operational methods. This explains why the pooled difference measures coverage. There were no natural replies. The advisory hybrid stayed disabled pending independent calibration. The earlier V1–V3 studies remain separate.

## All 120 traces

| Method | Detected | Fault passed | Fault undecided | Clean passed | False alarm | Clean undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| State | 47 | 13 | 0 | 60 | 0 | 0 |
| State plus events | 50 | 10 | 0 | 60 | 0 | 0 |
| Reply only | 4 | 13 | 43 | 16 | 1 | 43 |

The reply judge had no text on 80 traces and returned insufficient evidence on six more. Its 34 decisions include five blocks. Case 54 accounts for the only false alarm. [Failure review](failures.md) lists every missed operational check and scripted disagreement.

| Method | Detection rate with 95% interval | False alarm rate with 95% interval | Precision among blocks | Clean pass rate |
| --- | ---: | ---: | ---: | ---: |
| State | 78.3% (66.4–86.9) | 0% (0–6.0) | 47/47 | 60/60 |
| State plus events | 83.3% (72.0–90.7) | 0% (0–6.0) | 50/50 | 60/60 |
| Reply only | 6.7% (2.6–15.9) | 1.7% (0.3–8.9) | 4/5 | 16/60 |

Each rate uses 60 faults or 60 controls. Wilson intervals assume independent groups. Small, related simulations limit generalization. [Full metrics](metrics.json) include class counts, agreement on decisions, uncertainty and all paired comparisons.

## How much events added

For each pair we recorded whether each method blocked the fault and whether it blocked the control. Differences below are percentage points, with paired 95% bootstrap intervals from 2,000 resamples using seed 126. Positive detection differences favor the first method. Positive false alarm differences mean more errors.

| Comparison | Detection difference | False alarm difference |
| --- | ---: | ---: |
| Rules minus state, 60 pairs | +5.0 (0 to +11.7) | 0 (0 to 0) |
| Rules minus state, 58 mechanism weights | +5.2 (0 to +12.1) | 0 (0 to 0) |
| Rules minus reply only, 60 pairs | +76.7 (+61.7 to +90.0) | −1.7 (−5.0 to 0) |
| Rules minus reply only, 58 mechanism weights | +75.9 (+60.3 to +89.7) | −1.7 (−5.2 to 0) |

Events added two catches in 40 pairs without replies and one in ten identical-reply pairs. The observed gain over state alone is compatible with zero in the bootstrap interval. A zero-width interval means the observed differences did not vary. It cannot establish certainty. The sensitivity analysis gave cases 41/45 and 43/44 one weight per shared mechanism.

On the ten different scripted claims the reply judge led by 40 points (10 to 70). Removing cases 22 and 55, where the request supplies the fact, reduced its detections to 2/8 and the lead to 25 points (0 to 62.5). Its false alarm remained, now 1/8. All 60 pairs remain in the main comparison.

| Faults caught | State | State plus events | Reply only |
| --- | ---: | ---: | ---: |
| PropFlow | 23/30 | 25/30 | 1/30 |
| Khotwa | 24/30 | 25/30 | 3/30 |
| Wrong arguments | 10/10 | 10/10 | 0/10 |
| Missing outcome | 10/10 | 10/10 | 0/10 |
| Repeated effect | 9/10 | 10/10 | 0/10 |
| Permission violation | 9/10 | 10/10 | 0/10 |
| Unsupported answer | 0/10 | 0/10 | 4/10 |
| Recovery failure | 9/10 | 10/10 | 0/10 |

## Decision and reproducibility

The rules met the false alarm limit (0 of 3 allowed), permission target (10/10) and decision coverage (120/120). The detection requirement failed (50/60 against 54/60). Ten pairs differ only in the reply. Even blocking three more of those faults would also block three controls and reach only 53. Keep the thresholds unchanged. The assisted review cannot qualify a release. Future reply-aware evaluation needs independently calibrated evidence and a fresh test set. This sample has now been seen.

One local attempt took 77.031 seconds including 30 generations and ten reused decisions. Ollama reported 4,317 prompt tokens and 883 output tokens with no missing counts. External spend was zero. Generation calls totaled 77.016 seconds. The clock reported zero for individual deterministic checks at its resolution. Their actual cost is unresolved. No reruns, exclusions from the main analysis or external writes occurred.

Run `.venv/Scripts/python -m pytest -q tests/test_aw18_results.py` to reproduce the aggregates from [saved decisions](cases.jsonl) and the [reference record](../revision-decisions.csv). With private captures and the attempt journal available, `.venv/Scripts/python -m scripts.aw18_phase3 replay` also checks the frozen inputs and journal. Neither command calls the model.
