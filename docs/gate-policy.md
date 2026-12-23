# Offline CLI gate policy

All configured cases and repeats are required. The built-in CRM comparison uses a fresh clean baseline. A saved comparison pairs the candidate trials of the first and second evaluations by case ID and repeat, independently of execution order.

| Baseline | Candidate | Classification | Exit if alone |
| --- | --- | --- | --- |
| Pass | Pass | stable_pass | 0 |
| Pass | Block | regression | 1 |
| Block | Pass | recovery | 0 |
| Block | Block | persistent_failure | 1 |
| Either side absent | Any | unpaired | 2 |
| Either side incomplete | Any | incomplete | 2 |

An empty comparison, incompatible suite, policy, fixture or evaluator, or missing evidence prevents promotion. Exit 2 takes precedence over 1, then 0. [Mixed evidence](../reports/m3/mixed/comparison.md) retains both reasons. A standalone workflow suite applies the same priority to its trials. Its expected conflict detections are successful checks.

## Resume and recovery

Use one writer per output directory. SQLite stores the manifest and planned keys before execution. Each attempt starts separately and saves its checks, observation checksum and verdict together. Resume reuses completed pass and block results only for matching fingerprints, including the target. It retries incomplete, interrupted and damaged attempts. It keeps the earlier attempts in SQLite, and refreshes the report in the same directory. Keep the original fixture path accessible. Run a new evaluation after code, budget or fixture changes. Historical M1 records remain readable but lack manifests and cannot resume.

A fingerprint checks local consistency. Keep the database private and trusted. If an observation is damaged, a saved comparison returns incomplete. Resume the source run to collect new evidence. If a source has changed, run both sides again under compatible conditions. A comparison report is derived evidence and cannot itself be resumed.

## CI and exceptions

The [offline workflow](../.github/workflows/offline.yml) runs a clean synthetic candidate twice on pushes and pull requests. Manual runs can select duplicate or missing to verify failure. A nonzero command fails the job. Artifact upload runs even on failure. Repository administrators must require the smoke check in branch protection to prevent merges. Hosted enforcement has not been verified locally.

The CLI has no bypass. The release owner reviews policy changes. If an exception is needed, hold promotion until the owner records the affected cases, evidence, reason, reviewer, expiration date and corrective work in a reviewed change. Preserve the original result. Re-evaluate before expiry. A missing mandatory safety observation requires fresh evidence.
