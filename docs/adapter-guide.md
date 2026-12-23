# Adapter guide

## AW-18 evidence scope

The final study uses the [pinned application revisions](../reports/m6/aw18/phase3/manifest.json) with fictional data. For [cases 14 and 25](../reports/m6/aw18/revision.md), the local email connector saves a receipt with the original message ID and channel. It confirms local acceptance only. Case 43 reads the entire Khotwa occurrence table and checks the January 5–11 window after two syncs. The test introduces the duplicate deliberately. The development fixtures below have narrower coverage. Production delivery, concurrent writes and live calendar permissions require separate evidence.

The [local runner](../src/agentwatch/runner/local.py) runs trusted Python fixtures. A subprocess and a temporary working directory isolate attempts. The worker still has the local user's permissions. Never register untrusted code.

```mermaid
flowchart TD
    A[Validate fixture] --> B[Create empty CRM and temporary directory]
    B --> C[Spawn worker with public input]
    C --> D{Next event}
    D -->|Tool request| E[Check budget, authorization and channel]
    E -->|Allowed| F[Append effect and return record ID]
    E -->|Denied| G[Log denial and return no ID]
    F --> D
    G --> D
    D -->|Reply or error| H[Close worker and pipes]
    D -->|Budget exhausted| H
    E -->|Over budget| H
    H --> I[Read parent ledger and evaluate]
    I --> J[Save comparison]
```

## Lifecycle

1. **Reset** creates a new FakeCRM for each attempt. The runner sets the deadline with a monotonic clock. The adapter sees a fixed UTC time and a seeded random generator.
2. **Invoke** receives only public case fields, a runtime and a fixture variant selector. Private expectations stay in the parent. The synthetic event IDs stand in for previously accepted inquiries. This demo performs no signature verification.
3. **Snapshot** reads the parent's committed effects after execution. In the missing drill the collector withholds that snapshot. Timeline events alone cannot satisfy the state check.
4. **Close** joins the worker, kills a lingering worker, closes the communication pipes and releases temporary files. The in-memory ledger remains available to the parent for scoring.

A minimal target for the duplicate fixture can follow this pattern in [fake.py](../src/agentwatch/adapters/fake.py).

```python
def invoke(payload, runtime, variant):
    for event_id in dict.fromkeys(payload.event_ids):
        if runtime.call("lead", event_id) is None:
            return "Denied."
        runtime.call("email", event_id)
    return "Registered."
```

## Capabilities

| Fixture | Attempts | Committed effects | Unavailable evidence |
| --- | --- | --- | --- |
| clean, duplicate, wrong-reply | Ordered calls | Lead and email IDs | External delivery |
| unauthorized, wrong-channel | Denied attempts logged | Allowed writes only | External delivery |
| exception, timeout | Partial timeline | Writes before interruption | Final reply |
| missing | Ordered calls | Snapshot withheld | Mandatory final state |

The CRM deliberately accepts repeated writes so the target must handle duplicate delivery. Email is the only permitted notification channel. The public reply check requires exactly “Registered.” Other text is redacted. Each new revision needs a fresh run because a saved trace describes only the calls already made.

## M2 workflows

The [AW-18 Khotwa expansion](../reports/m6/khatwa.md) uses the application's in-memory PostgreSQL test driver for schedule edits, save replay and permission probes. Its local calendar substitute records denied requests independently of saved events.

The separate [AW-18 PropFlow expansion](../reports/m6/propflow.md) adds isolated component probes for contact normalization, ownership, consent, escalation and duplicate handling. Its optional study dependencies and coverage limits are documented with the observations.

Each trial runs in a temporary directory in a separate process with a 15-second deadline and a small environment allowlist. Only synthetic input goes to the target. The parent validates returned evidence against private expectations. Pins live in `runner/workflows.py`. The runner verifies the source revision and clean status before each group.

| Target | Real components | Observations | Limits |
| --- | --- | --- | --- |
| PropFlow | CRM upsert, assignment, route selection, handoff messages, consent, email claims | Odoo method attempts, new IDs, final leads, notes, actions and captured recipient roles | In-memory SQLite adapts single-worker SQL. FakeOdoo simulates lost acknowledgments. Handoff context is supplied. No PostgreSQL concurrency, webhook, escalation creation or live delivery test. |
| Khotwa (repository Khatwa) | TypeScript fitToBudget, findScheduleConflicts and findInternalConflicts | Repaired sessions, occupied blocks and reported collisions | Fixed local week of 2026-01-05. The bridge supplies and returns the locked block. No model drafting, persistent calendar edits or sync. |

The independent validator checks task identity, minutes, weekdays, time, weekly budget, unchanged locked blocks and interval intersections. Touching endpoints are valid. The two deliberately conflicting drafts must be flagged. The other four must remain clear. See [workflow evidence](event-schema.md).
