# AW-18 advisory evaluator and prospective pilot

**Release remains on hold.** This work uses the 12 M4 development groups and a separate six-task collection pilot. The 60 original evaluation groups remain unscored. The release thresholds and the [v2 amendment](../../docs/evaluation-v2.md) are unchanged.

## Development results

Each row covers 12 injected faults and 12 controls. Abstentions count against recall. [Detailed metrics](calibration-rehearsal.json) include class recall, agreement and kappa on decided cases. The reference here is the fixture design. Independent agreement remains unknown.

| Method | Faults caught | Faults passed | Faults undecided | Clean passed | False alarms | Clean undecided |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules | 10 | 2 | 0 | 12 | 0 | 0 |
| Reply only, raw | 1 | 4 | 7 | 3 | 0 | 9 |
| Hybrid, raw | 11 | 1 | 0 | 12 | 0 | 0 |
| Reply only, calibration rehearsal | 0 | 0 | 12 | 0 | 0 | 12 |
| Hybrid, calibration rehearsal | 10 | 1 | 1 | 12 | 0 | 0 |

The raw hybrid caught the false PropFlow handoff claim and missed the Khotwa occupied-slot denial. The added block had support from just one scenario. With calibration it goes to review. The baseline has zero decisions after filtering. Its zero false alarms offer no evidence of reliability. Ten M4 pairs have identical visible requests and replies. This exercise cannot establish performance on natural answers.

## How decisions work

The [evaluator](../../src/agentwatch/study/evaluator.py) uses pinned Qwen3 4B locally with no tools. The baseline sees S1 request and S5 reply only. The factual judge sees S1 through S5. Each must cite S5 and either S1 for the baseline or observed evidence for factual checking. Citation validation checks the references, without establishing that the reasoning is correct. Identical projected inputs share one generation per method (38 distinct inputs in this run). Invalid, unavailable, truncated or insufficient responses yield an abstention.

[Calibration](../../src/agentwatch/study/calibration.py) estimates the fraction correct separately for each method and pass/block verdict. For the hybrid, only rules passes contribute to the fit. Rules blocks and incomplete outcomes always stand. A missing mandatory reply forces abstention on a rules pass. Only explicitly optional, absent text with otherwise available evidence can leave the rules pass alone. The caller must provide the correct deterministic outcome and required-evidence policy.

The exploratory filter retains a verdict with at least 90% observed agreement and two distinct supporting scenario groups. This small-sample safeguard was chosen during development. It gives no statistical confidence guarantee. The rehearsal fits on 11 groups and predicts the remaining pair, repeating for each group. Each trace contributes once. Full-fit bins are shown separately. These results are exploratory because the policy was developed on these fixtures. Obtain more disjoint examples of false claims and ambiguous replies before qualification. Freeze the policy before testing.

## Reproduce locally

Use the project environment with the propflow dependency group, pinned application checkouts and the model revisions in the two modules. Run from the repository root. In a separate PowerShell terminal start the local server and stop it after collection and development scoring.

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11540"
$env:OLLAMA_NO_CLOUD = "1"
$env:OLLAMA_MAX_LOADED_MODELS = "1"
ollama serve
```

Use fresh paths for each run. Keep the original worksheets unchanged.

```powershell
$dev = ".agentwatch/studies/evaluator-dev-replay"
$pilot = ".agentwatch/studies/natural-pilot-replay"
.venv/Scripts/python -m agentwatch.study.evaluator $dev
.venv/Scripts/python -m agentwatch.study.calibration $dev "$dev/rehearsal.json"
.venv/Scripts/python -m agentwatch.study.natural freeze $pilot
.venv/Scripts/python -m agentwatch.study.natural collect $pilot
.venv/Scripts/python -m agentwatch.study.natural verify $pilot
```

For human fitting, give independent reviewers only copies of the development review.csv and the [annotation guide](../../docs/annotation-guide.md). Preserve their votes, resolve disagreements separately and supply a complete adjudicated sheet with reasons citing span IDs. Equivalent and insufficient rows stay in the counts and are excluded from fitting. Confirm independence through the review process. The flag records an operator declaration and cannot authenticate authorship. Never use assisted votes as independent labels.

```powershell
.venv/Scripts/python -m agentwatch.study.calibration $dev "$dev/fit.json" --adjudicated "$dev/resolved.csv" --attest-independent-human
```

For a separate approved advisory sample, construct `Calibrated(dev_path, resolved_path, fit_path)` with Python Path objects. Call `evaluate(client, group, trace, rules, reply_required=True)` with a local HTTPX client configured as in the evaluator. It checks the revision and rejects reused development IDs and groups. Check source lineage separately before sampling. The fit must reproduce from the same evidence, code, predictions and review. No development fit automatically qualifies a method for release.

## Natural-reply collection

The [collector](../../src/agentwatch/study/natural.py) froze six synthetic tasks, two alternating prompt variants, pinned software and model, one isolated workflow call per execution, timeouts and zero retries. Qwen2.5 7B Instruct generated each final answer from the request and projected result during that execution. These are live answers from the pilot wrapper around PropFlow and Khotwa fixtures. Native application chat behavior remains unmeasured. No live customer messages were sent.

All 12 attempts completed with distinct review IDs. Treat the two variants as related observations within each task. No accuracy estimate or fault quota applies. Keep this pilot out of confirmatory samples. The pilot was inspected during development. Independent reviewers should receive only shuffled worksheet copies and instructions, without this report.

- Both answers for task 4 deny a Saturday conflict recorded for day 6.
- For task 2, distinguish preparation from actual delivery. The tool records prepared roles only.
- For task 6, define whether a session means a recurring plan entry or a single occurrence before designing a fresh sample.

The ignored study directory keeps the plan, start marker, private records, review CSV and integrity manifest. The run ID binds raw text, visible text, state and timing. Synthetic-only marker screening withholds suspect answers and preserves failed attempts. It is insufficient for real personal data. Inspect before sharing. Verification detects local changes against the manifest and current pinned inputs. Interrupted runs must be preserved separately and disclosed. Replaying these six tasks does not create an independent test set.

| Local record | Digest |
| --- | --- |
| Frozen pilot protocol | 84ea395b23738b3439f8ce5809646d0b6289fb01d7f10abe2f3bad45d1d9855a |
| Ordered pilot records | 1075978a65102d27a45268e7d33157d3576520044fe1b01df08c64ef770771a3 |
| Blank pilot worksheet | 83821f26909bd4b01124a0d495a463d7f25b81646edc3a6c2338b83a4c8ff361 |
