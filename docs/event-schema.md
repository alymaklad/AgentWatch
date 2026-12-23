# M2 workflow evidence

Each run directory contains a summary, a comparison and one JSON line per case. The run ID in the summary scopes event IDs. A row identifies the case, pinned source revision, gate, issues, typed observations and ordered events. The case is the parent of all events. There are no nested spans yet.

| Field | Meaning |
| --- | --- |
| id | Case ID followed by the one-based sequence, stable for the same event order |
| seq | Collection order within a case |
| at | UTC collection time, including when the parent reads buffered events. Do not infer tool latency from it. |
| kind | request, attempt, commit, capture, schedule or complete |
| detail | Allowed Odoo method, newly created numeric lead ID or recipient role |
| decision, conflicts | Schedule clearance or block and session names with ISO weekday |
| verdict | Final pass, block or incomplete |

A create attempt may commit even when its acknowledgment is lost. A commit here means a new ID appeared in fake Odoo. Edits and notes are visible through actions and final note IDs. A capture records one prepared send in the synthetic inbox. No delivery is attempted. The schedule event describes a proposed plan only.

When importing evidence, key by run ID and event ID. Ignore identical copies and reject conflicting copies. Import and resume are future features. Keep repeated target attempts even when they refer to the same record.

Only closed observation schemas enter the report. The collector excludes target output on parse failure, raw errors, addresses, free text, message bodies and credentials. An unavailable source, missing runtime, timeout, unsupported observation or inconsistent ledger trace gives exit 2. Known mismatches give exit 1.

## Replay example

In [the saved cases](../reports/m2/cases.jsonl), find `propflow-lost-ack`. Check the create attempt against the commit for lead 1, the final list [1] and one customer capture. The action is updated because PropFlow recovered the existing record. For a changed target run the suite again against a reviewed pin. Reading this record only explains the original behavior.

## M3 history

Schema version 3 applies to the summary. Both suites export events with a UTC timestamp, sequence, kind, ID and parent trial key. Within a run, IDs include role, case, repeat and sequence. Use run ID and attempt ID to distinguish retried attempts. CRM events also include reply, denied and error kinds. For the CRM demo, a commit represents a new lead or captured email. Workflow events retain the semantics above. Each JSONL row includes checks and a gate. Paired exports keep source run IDs and add a side field. The comparison ID belongs to the summary.

Local SQLite adds manifests, attempts, observations, observation_hashes and checks to the existing runs table. Only the three exported report files are intended for CI. Database configuration can include local paths.
