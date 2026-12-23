# Advisory judge card

## AW-18 exploratory comparison

The [frozen study protocol](aw18-phase3.md) supplied only a fictional request and answer to the local reply judge on loopback port 11434. The [manifest](../reports/m6/aw18/phase3/manifest.json) records the exact prompts, schema, runtime and model digest. Identical input shared a decision. There were 30 generations, ten reuses, 80 traces without text and six further abstentions. The judge caught four of ten incorrect scripted claims and blocked one correct claim. It detected no failures behind identical replies. No natural replies were included.

The [review of case 54](../reports/m6/aw18/phase3/failures.md) explains why blocking both sides can count as a detection and a false alarm. Independent calibration is still missing. The hybrid stayed disabled and no model can authorize release.

## Earlier development study

This development study asks whether a local model can assess task completion and factual claims from five synthetic evidence spans. No model score affects the release gate. Human calibration is pending.

## Protocol

- Local Ollama model `qwen3:4b`, revision `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`.
- The [protocol](../reports/m4/metrics.json) records the exact rubric, JSON schema and options under `protocol`. Temperature 0, seed 17, 2,048-token context, 110 generated tokens maximum, thinking disabled, no tools. The [client](../src/agentwatch/study/judge.py) connects to loopback port 11540 and checks the installed revision before inference.
- Each request contains one case with S1 request, S2 observed state, S3 permission log, S4 completion and timing, S5 final reply. No source IDs, app names, paired counterpart, mutation assignment or earlier scores are supplied. Each item is judged independently. There is no side-by-side text ordering.
- Supported maps to pass, contradicted to block and insufficient to incomplete. Malformed JSON, invalid IDs and citations without any S2–S4 observation yield incomplete. Citation membership does not guarantee semantic support. Two contradictory reason codes were flagged for review after scoring. The primary counts retain the observed verdicts.
- The [recorded judgments](../reports/m4/judge.jsonl) bind inputs and protocol to hashes. Replay verifies coverage and shape and performs no inference. A fresh model run may differ. Review the judge again whenever the model, template, evidence schema, domain or language changes.

## Development results

Against the injection design, Qwen caught 8/12 faults and flagged 1/12 controls. It missed both unauthorized attempts, the wrong lead ID and the incorrect schedule duration. It flagged a clean duplicate delivery despite one lead and one email. The model recognized both unsupported replies that the state and event rules missed. See the [disagreement table](../reports/m4/comparison.md).

| Synthetic reference | Model block | Model pass | Abstain |
| --- | ---: | ---: | ---: |
| Fault | 8 | 4 | 0 |
| Control | 1 | 11 | 0 |

This measures agreement with injected labels only. Human agreement, reviewer disputes and calibration against independent labels stay unmeasured until [review](annotation-guide.md). Do not generalize from these English fixtures to production or use this judge to override a required check.
