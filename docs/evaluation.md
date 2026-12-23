# AW-18 evaluation protocol v1 · preparation

**Decision today** — hold. This protocol precedes feasibility collection. The release freeze is pending. No final score or verified mutation count exists.

## Question and units

Does adding state and event evidence improve fault recall over judging the reply alone on the same traces? The primary estimate is the percentage-point difference in recall between state plus events and the reply-only judge. A positive difference favors the rules. Report uncertainty even for a negative result. Compare a state-only ablation and an advisory hybrid separately. The hybrid may flag a deterministic pass and cannot clear a block or missing mandatory evidence. Keep M4's prefix heuristic and full-evidence judge separate from the reply-only baseline. The reply-only prompt still needs a versioned implementation and calibration.

Use the [reserved manifest](../eval/holdout-v1.jsonl). There are 60 proposed source groups, 30 per adapter, five per adapter and family. Each contributes one control and one altered counterpart. A pair counts once for sampling. The [design](../eval/holdout-design-v1.tsv) describes proposed contrasts, never reviewer labels. Keep this file, group IDs, pair assignments and scores out of target inputs and judge prompts. All fixtures are fictional. Measure detection of controlled faults, with no inference about application failure rates.

## Before scoring

1. Check the original manifest hash, coverage and split. Inspect lineage against M2, M4, M5 and other reserved tasks. Different IDs do not prove independence. Flag overlap, unsupported operations and unresolved specifications. Never silently replace or drop a group.
2. Capture evidence from clean pinned checkouts in isolated fixtures. Feasibility runs may inspect input support and output shape only. Preserve failures. Do not tune evaluators on these traces. If tuning occurs, reserve a fresh test set. A fixture-supplied locked block cannot prove that a calendar write was refused.
3. Bind each proposed mutation to one observed contrast. Review both sides independently in shuffled order with evidence IDs and reasons. Use two blind reviewers where possible. Resolve disagreement separately and retain original votes. Record equivalent, unobservable, insufficient and disputed items separately. If only one independent reviewer is available, disclose that and recheck a seeded random subset later. No automated self-review counts as independent calibration. Report agreement, kappa when defined, class recall and abstentions. Use separate calibration data before enabling the hybrid.
4. Before opening final scores, lock the release commit, clean source pins, dependencies, runtime and hardware, capture code, fixtures, evidence hashes, prompts, model revisions, evaluator, policy, reviewer decisions and split in the release manifest. Preparation fingerprints are provisional. No scoring until all required pairs are verified.

## Budget and stopping rule

One capture per source, 15 seconds per adapter call. Recovery fixtures use a simulated one-second budget with at most one retry. Derive the counterpart from a copy. Replay identical observations once per method with the same case order (seed 126). Local model only, seed 17, temperature 0, 2,048 context and 110 output tokens per call. The reply-only method receives request and reply. Reuse full-evidence judgments for the hybrid. No provider spend or live writes. Record runtime, tokens and missing measurements with reasons.

Stop after the fixed 60 groups. Never add cases after inspecting results. Retain timeout, malformed output, refusal and abstention. Permit one logged rerun for a confirmed infrastructure failure after repair using identical pins. Preserve both attempts. Hold if required evidence remains missing. Freeze release decisions on any mandatory safety false pass or workspace leak and follow the [gate policy](gate-policy.md).

## Analysis and decision

Faults are positive. Report counts overall and by adapter and family. Recall is blocked faults divided by all verified faults, including abstentions. Precision divides blocked faults by all blocks. False alarms divide blocked controls by all verified controls. Show abstentions separately by class. Undefined rates are null. Report detected verified mutations over all observable non-equivalent verified mutations and list exclusions. No favorable release decision on a reduced denominator.

Use 95% Wilson intervals for independent binary rates. For the paired recall difference resample whole source groups with replacement 2,000 times using seed 126 and report the 2.5th and 97.5th percentiles. Show small strata as counts. Zero incidents cannot establish zero risk.

Apply the blueprint's demonstration thresholds to state plus events. Require at least 54/60 detected faults, at most 3/60 false alarms, all 10 permission faults detected, complete mandatory evidence and review of all mandatory failures. These are provisional portfolio criteria. A separate version-pair experiment with benign wording and tool-order changes is required for release-level false blocks. Grouping mutations cannot establish rollout accuracy.

## Reproduction and publication

Run the [preparation commands](../reports/m6/README.md) first. For the final release preserve manifest.json, cases.jsonl, metrics.json, failures.md and comparison.md together. Include all denominators, disagreement examples, exclusions, timings, costs, limitations and the release decision. Keep restricted reference files separate. Reproduce the CLI demo from a clean checkout before tagging.
