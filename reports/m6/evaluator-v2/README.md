# Evaluator V2 · first development checkpoint

For the frozen version and fresh sample, see [candidate 1](candidate.md). This page describes the earlier prototype at commit 88a5866.

The owner [approved 15 recommendations](../validation-approvals.csv), including the six close calls. The assisted reference remains 33 passes and 15 failures. Approval resolves the project decisions. Independent human labels are still pending.

## What changed

V1 remains frozen at the [original source manifest](../validation-freeze.json). Its entire source directory participates in verification. The experimental [V2 package](../../../evaluator_v2/) lives outside that directory. It is advisory and is not connected to release automation.

1. [Extraction](../../../evaluator_v2/extract.py) identifies requested fields in English and asks the pinned local Qwen3 model for values, supporting quotes and possible retractions. The model sees only the question, reply and field names. It receives no observation, answer key or prior verdict.
2. [Verification](../../../evaluator_v2/verify.py) preserves V1 deterministic blocks and missing-evidence outcomes. It checks quoted text, normalizes values and derives expected answers from observed counts, ordered histories and schedule intervals. Contradictory values, grounded refusals and denied schedule evidence can block. Missing support, empty extractions and ambiguous scope can leave the outcome incomplete.
3. [Replay](../../../evaluator_v2/replay.py) checks the extraction protocol, inputs and saved cache. The comparison joins reference judgments only after scoring. Identical visible inputs share an extraction. A pass applies to the recognized requested fields. Extra claims and ambiguous language can still escape detection.

## What happened

The [pilot](pilot.json) used 60 earlier replies. A service interruption left a partial four-record cache in v2-pilot-01. A new complete run in v2-pilot-02 produced 34 passes, 16 blocks and 10 incomplete results after adjusting value normalization. These are decision counts, not accuracy measures.

The [comparison](comparison.json) covers 48 previously reviewed replies to 24 questions. It is an exploratory regression comparison. The team knew V1's errors before designing V2. Neither this sample nor the pilot qualifies as new independent evidence for V2. The separate 120 reserved traces remain untouched.

| Method | Faults blocked | Faults passed | Faults undecided | Good replies passed | False alarms | Good replies undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frozen raw V1 | 3 | 10 | 2 | 33 | 0 | 0 |
| V2 prototype | 8 | 1 | 6 | 30 | 0 | 3 |

V2 detected 8/15 failures (53.3%). It made 39 decisions and deferred nine. The improvement comes with a higher review workload. The only incorrect pass was task 11 checked. It provided both counts and incorrectly disputed their adequacy. Both task 15 replies remained unresolved because the question parser treated a duration request about a Sunday occurrence as also asking for an occurrence count. Other unresolved fields include counts with units, an action synonym, indirect overlap wording and named entries.

Next, test stronger links between quotes and their units, separate requested quantities from contextual nouns and check unsupported retractions. Use additional disjoint examples. Lock a candidate before collecting a fresh V2 validation set. Keep deployment on hold.

## Reproduce locally

Use the repository root and the existing private data. These commands replay saved extractions offline.

```powershell
.venv/Scripts/python scripts/verify_validation.py
.venv/Scripts/python -m evaluator_v2.replay .agentwatch/studies/v2-pilot-02
.venv/Scripts/python -m evaluator_v2.replay .agentwatch/studies/v2-comparison-01
.venv/Scripts/python -m pytest tests/test_evaluator_v2.py -q
```

For fresh model calls use the [local server setup](../evaluator.md#reproduce-locally) and a new directory for each extraction. The comparison requires the original blank, verified review-by-run worksheet. Private quotes and extraction caches stay local.

```powershell
.venv/Scripts/python -m evaluator_v2.collect comparison .agentwatch/studies/v2-comparison-rerun
.venv/Scripts/python -m evaluator_v2.replay .agentwatch/studies/v2-comparison-rerun
```
