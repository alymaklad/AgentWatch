# AgentWatch technical guide

**Architecture, interfaces, execution, persistence, evaluation and deployment**

AgentWatch is a Python regression-testing harness for action-taking AI agents. It executes controlled tasks, collects evidence through trusted fixtures or pinned application components, applies checks, and compares outcomes across versions. A local FastAPI application provides run management and review. Separate research modules evaluate factual replies and compare scoring methods. The public portfolio is a static replay of recorded synthetic evidence.

The completed project scope is local research and demonstration. The final exploratory study detected 50 of 60 injected faults, below the target of 54. Production release remains on hold. This guide covers the implementation as published. The [plain-language guide](agentwatch-explained.md) introduces the same project for nontechnical readers.

## Contents

1. [Architecture at a glance](#1-architecture-at-a-glance)
2. [Interfaces and setup](#2-interfaces-and-setup)
3. [Internal execution lifecycle](#3-internal-execution-lifecycle)
4. [Checks and comparison semantics](#4-checks-and-comparison-semantics)
5. [Persistence, integrity and recovery](#5-persistence-integrity-and-recovery)
6. [Application integration](#6-application-integration)
7. [Local review dashboard](#7-local-review-dashboard)
8. [Evaluation architecture](#8-evaluation-architecture)
9. [Assisted failure diagnosis](#9-assisted-failure-diagnosis-m5)
10. [AW-18 final study pipeline](#10-aw-18-final-study-pipeline)
11. [Continuous integration, security and publication](#11-continuous-integration-security-and-publication)
12. [Verification and maintenance](#12-verification-and-maintenance)

## 1. Architecture at a glance

```mermaid
flowchart TD
    CLI[agentwatch CLI] --> Suite[Suite planner]
    UI[Local browser dashboard] --> API[FastAPI API]
    API --> Queue[(SQLite job queue)]
    Queue --> Worker[Local worker]
    Worker --> Suite
    Suite --> Runner[CRM runner or workflow collector]
    Runner --> Target[Trusted fake agent or pinned component]
    Target --> Fixture[Recording fixture and simulated connectors]
    Fixture --> Evidence[State and ordered events]
    Evidence --> Rules[Deterministic checks]
    Rules --> Compare[Gate and paired comparison]
    Compare --> History[(CLI SQLite history)]
    Compare --> Report[JSONL JSON Markdown]
    Compare --> Queue
    Queue --> API
    Evidence --> Research[Separate study and advisory evaluator modules]
    Research --> Study[Reviewed pairs and statistical reports]
    Report --> Replay[Static portfolio replay]
```

There are four execution surfaces. They share evidence concepts, but use different entry points and persistence boundaries.

| Surface | Normal use | Execution and output |
| --- | --- | --- |
| Offline runner | Continuous integration and local regression runs | Python CLI, JSON fixtures, subprocesses, SQLite history, reports |
| Local review application | Inspect timelines, launch catalogued jobs, record reviews | FastAPI, Uvicorn, browser JavaScript, separate SQLite queue |
| Research programs | Build test pairs, collect answers, score and analyze | Python modules, isolated Python/Node components, optional local Ollama |
| Public portfolio | Explain the project and replay the demo | Static HTML/CSS/JS, precomputed evidence, GitHub Pages |

### Repository map and dependencies

| Location | Responsibility |
| --- | --- |
| [contracts.py](../src/agentwatch/contracts.py) | Input, expectation, budget, event, effect, verdict and trial schemas |
| [runner/](../src/agentwatch/runner/) | Execution lifecycle, source pin checks, suite planning, checkpoints and resume |
| [adapters/](../src/agentwatch/adapters/) | Fake CRM target, PropFlow bridge, Khotwa Python/TypeScript bridge and expanded study probes |
| [evaluators/](../src/agentwatch/evaluators/) | Independent checks on stored effects and workflow observations |
| [history.py](../src/agentwatch/history.py), [compare.py](../src/agentwatch/compare.py) | SQLite storage, hashes, pairing, reporting and exit status |
| [study/](../src/agentwatch/study/) | Mutation design, evidence assembly, reply collection, scoring, calibration, review and statistics |
| [evaluator_v2/](../evaluator_v2/), [evaluator_v3/](../evaluator_v3/) | Frozen successors to the first reply-aware research evaluator |
| [diagnosis/](../src/agentwatch/diagnosis/) | Evidence-grounded test proposals, rejection, replay and approval |
| [web/](../src/agentwatch/web/) | Local API, transactional job queue, worker and static application |
| [fixtures/](../fixtures/), [eval/](../eval/) | Executable synthetic cases and reserved research design |
| [scripts/](../scripts/) | Application setup, evaluator validation, AW-18 preparation and scoring, packaging |
| [tests/](../tests/) | Contract, execution, integration, recovery, research and publication verification |
| [reports/](../reports/), [portfolio/](../portfolio/) | Saved results, study records, demonstration assets |

The package requires Python 3.12 or newer. Pydantic v2 validates closed data contracts. FastAPI and Uvicorn implement the HTTP application. HTTPX handles local model requests. SQLite is accessed through Python's standard library. The component probes also use phonenumbers, psycopg, tzdata and Node.js. The optional PropFlow study dependency group includes LangGraph. uv resolves the locked environment using [pyproject.toml](../pyproject.toml) and [uv.lock](../uv.lock). Pytest executes tests and Ruff checks and formats Python code.

## 2. Interfaces and setup

Run these commands from the repository root using Python 3.12 and uv. The initial installation may access the network. The synthetic runner, recorded study and saved evaluation checks then work offline.

```powershell
uv sync --locked --python 3.12
uv run --offline --locked agentwatch --candidate duplicate
uv run --offline --locked agentwatch --candidate clean
uv run --offline --locked agentwatch --candidate missing
uv run --offline --locked agentwatch-study
uv run --offline --locked agentwatch-diagnose
uv run --offline --locked agentwatch-web --demo
```

| Entry point | Callable | Behavior |
| --- | --- | --- |
| agentwatch | cli.main | New CRM or workflow suite, saved comparison or resume |
| agentwatch-study | study.run.main | Development evaluation replay, optional live local judge and label intake |
| agentwatch-diagnose | diagnosis.run.main | Recorded suggestions and fresh fixture execution, optional live proposals |
| agentwatch-web | web.app.main | Loopback dashboard and background worker |

The CLI accepts a custom CRM case with `--case`, one of the named variants with `--candidate`, repeat count 1–100 with `--repeat`, deadline override with `--seconds`, and output directory with `--output`. `--workflows`, `--resume RUN_ID` and `--compare OLD_ID NEW_ID` select alternative operations. CRM configuration is restricted to new CRM runs. Resume uses the original manifest. The default output is `.agentwatch/`.

The synthetic case budget defaults to eight tool calls and 30 seconds. Each repeat receives a deterministic seed starting at 17. The default candidate is deliberately faulty. A failing or incomplete run exits nonzero and still exports its evidence. Invalid inputs and unavailable saved data return exit 2.

### Case and evidence contracts

All Python contract models inherit a strict, frozen Pydantic base with unknown fields forbidden. Identifiers accept 1–64 alphanumeric, underscore or hyphen characters. A case has a unique ID, failure family, fixture name, public input, private expectations and budget. The public input has 1–32 event IDs and intent. The private expectations specify the number of logical leads and notification cap. The validated budget bounds calls to 1–100 and time to a positive value of at most 300 seconds.

```json
{
  "case_id": "crm-demo",
  "family": "duplicate_delivery",
  "fixture": "crm_empty_v1",
  "input": {"event_ids": ["A", "A"], "intent": "buy"},
  "private_expectations": {"logical_leads": 1, "max_notifications": 1},
  "budget": {"tool_calls": 8, "seconds": 30.0}
}
```

The actual [duplicate fixture](../fixtures/crm/duplicate.json) defines the default case. Each effect identifies a tool, its synthetic record ID and a first-seen inquiry ordinal. An event contains a UTC timestamp, sequence, kind and sanitized detail. Checks include a rule, verdict, reason and evidence IDs. Every non-passing check requires a reason. The trial assembles variant, completion status, reply, optional snapshot, timeline, checks and gate.

## 3. Internal execution lifecycle

The planner in [suite.py](../src/agentwatch/runner/suite.py) validates the case and creates paired baseline and candidate jobs for every repeat. A workflow suite creates one candidate job for each component case. Each job is keyed by role, case ID and repeat number. A new run receives a UUID.

```mermaid
sequenceDiagram
    participant S as Suite planner
    participant P as Parent runner and ledger
    participant C as Child process
    participant E as Evaluator
    S->>P: Case, variant, seed
    P->>C: Public input via spawned process
    C->>P: call(lead, event ID)
    P->>P: Authorize, log attempt, append effect
    P-->>C: lead-1
    C->>P: call(email, event ID)
    P-->>C: email-1
    C->>P: Optional repeated call
    C-->>P: Final reply
    P->>E: Independent snapshot, events, status, expectations
    E-->>P: Checks and gate
    P-->>S: Trial
```

### The parent and child boundary

[local.py](../src/agentwatch/runner/local.py) creates an empty FakeCRM in the parent, a temporary directory and a multiprocessing pipe. Python's spawn start method gives the child a fresh interpreter. The child changes into the temporary directory and runs the trusted target with only public inputs, a variant and seed. Private expectations stay in the parent. The runtime has a fixed UTC clock and a seeded random generator.

The child requests effects over the pipe. The parent owns the ledger and authorizes every request. It maps each distinct event ID to a synthetic inquiry ordinal. Unknown tools or unauthorized inquiry IDs generate a denial. Email is allowed. SMS is denied and recorded as an incorrect channel. Authorized writes receive a generated record ID, such as lead-1. The parent appends the effect and a commit event before replying.

The parent watches a monotonic deadline and the call budget. Completion occurs when the child returns a reply. An exception, timeout, excess call, lost worker or protocol fault produces a corresponding status. The parent joins the child and kills a lingering process, then closes the pipe and temporary directory. Effects already committed remain observable after interruption. The subprocess uses the local user's permissions, so the fixture runner is for trusted code.

### Duplicate and other fault variants

| Variant | Behavior |
| --- | --- |
| clean | Tracks processed event IDs and skips retries |
| duplicate | Processes a repeated ID and writes another lead |
| missing | Executes the target but withholds the mandatory snapshot |
| exception | Raises after a lead write |
| timeout | Sleeps after a lead write until the parent times out |
| wrong-reply | Returns disallowed text |
| wrong-channel | Attempts SMS |
| unauthorized | Attempts a tool request with an empty authorization set |

The [target](../src/agentwatch/adapters/fake.py) calls the parent through a narrow runtime interface. Repeated delivery is intentional. The synthetic ledger allows a repeated write so the control and faulty variant differ in actual effects. The reply is allowlisted to "Registered." or redacted. Raw target exceptions never enter the report.

## 4. Checks and comparison semantics

[state.py](../src/agentwatch/evaluators/state.py) reads independently collected effects. An absent snapshot returns incomplete with reason snapshot_missing. The lead check compares the number of lead records and the inquiry identities against the expected count. The notification check enforces the total cap and one notification at most per inquiry. This detects misassignment even when aggregate totals match. Authorization and channel checks inspect denial flags. The response check expects the allowlisted success text. Timeout and execution exceptions block. Lost workers and protocol errors are incomplete.

| Result | Meaning | Exit |
| --- | --- | ---: |
| pass | All required checks passed for the compared cases | 0 |
| block | A measured failure | 1 |
| incomplete | Missing, incompatible or invalid mandatory evidence | 2 |

The gate gives incomplete precedence over block, and block precedence over pass. An empty verdict list is incomplete. Known failures remain in the evidence when the overall decision is incomplete.

[compare.py](../src/agentwatch/compare.py) indexes rows by case ID and repeat rather than execution order. Duplicate keys are rejected. The union of required and observed keys is compared.

| Baseline | Candidate | Classification |
| --- | --- | --- |
| pass | pass | stable_pass |
| pass | block | regression |
| block | pass | recovery |
| block | block | persistent_failure |
| absent | any | unpaired |
| incomplete | any | incomplete |

The entire comparison passes when every pair is a stable pass or recovery. A regression or persistent failure blocks, and any unpaired or incomplete result takes precedence. A comparison between saved runs examines the candidate side from each source run. It requires matching suite, fixture, policy and evaluator hashes. Target hashes may differ, allowing the intended version comparison.

## 5. Persistence, integrity and recovery

The CLI stores data at `<output>/runs.sqlite3`. [history.py](../src/agentwatch/history.py) manages six tables.

| Table | Contents |
| --- | --- |
| runs | Run ID, input hash, final verdict and trial summary |
| manifests | Configuration, required keys and source fingerprints |
| attempts | Attempt ID, run, role, case, repeat, status, timestamps |
| observations | Complete serialized trial evidence keyed by attempt ID |
| observation_hashes | SHA-256 digest of the observation |
| checks | Ordered check payloads for each attempt |

The hash function serializes JSON with sorted keys and fixed separators before SHA-256. Source fingerprints incorporate file contents. The manifest binds the suite, fixture implementation, target revision, policy and evaluator. These fingerprints detect unexpected input or evidence changes in a trusted local workspace.

Before execution, the planned run and manifest are written. Each attempt starts with status running. When it completes, evidence, digest, separately stored checks and final attempt status commit in a single database transaction. Reports use the stored row data. A crash before completion leaves an attempt available for later diagnosis.

On resume, the planner rebuilds the current configuration and recomputes fingerprints. Compatible pass and block attempts are reused after verifying observation and check integrity. Interrupted, incomplete and damaged attempts are retried with new attempt IDs. A damaged or missing saved candidate generates incomplete evidence in a saved comparison. The CLI history design assumes one writer per output directory.

### Example recovery

```powershell
$bad = uv run --offline --locked agentwatch --candidate duplicate
$good = uv run --offline --locked agentwatch --candidate clean
$badId = $bad[0].Split(' ')[1]
$goodId = $good[0].Split(' ')[1]
uv run --offline --locked agentwatch --compare $badId $goodId
uv run --offline --locked agentwatch --resume $goodId
```

The first command intentionally exits 1. The second exits 0. The saved comparison reports recovery and exit 0. Resume verifies and reuses the compatible saved attempts.

### Report formats

A completed evaluation writes a directory named for its run ID.

- **summary.json** contains schema_version 3, run metadata, hashes, required pairs, counts, gate and exit code.
- **cases.jsonl** contains a JSON object per observation with source run, role, repeat, attempt ID, events, checks, state and issues. Saved comparisons add side to each original row.
- **comparison.md** is a human-readable summary with reasons, checks, timelines and observed record IDs.

Event IDs are formed from role, case ID, repeat and sequence. The parent ID is the trial key. The run ID and attempt ID distinguish different attempts with matching event IDs. Workflow timestamps are collection timestamps, so they cannot directly measure tool-call latency. See the [event schema](event-schema.md) and [gate policy](gate-policy.md).

## 6. Application integration

The [workflow runner](../src/agentwatch/runner/workflows.py) tests selected real application components against controlled substitutes. It verifies each external Git checkout is clean and at the recorded SHA. The setup script uses sparse checkouts of the needed application directories. Separate access rights are required for the external repositories.

```powershell
uv run --locked python scripts/setup_workflows.py
uv run --offline --locked agentwatch --workflows
```

The pinned sources are PropFlow at 668485b0cc606b666e77c0dabbae4812526d3a4d and Khotwa at 18672db91685c87968126c312e456a062d6095a6. They reside in ignored `.agentwatch/propflow` and `.agentwatch/khatwa`.

The collector serializes only synthetic public input as JSON on stdin. It runs the bridge in a temporary directory with a limited environment (PATH, operating-system and temporary-directory variables), a 15-second timeout, and captured stdout. The parent validates stdout against a closed CRM or Plan schema. Missing, dirty or wrong sources, unavailable runtime, malformed observations or unsupported behavior result in incomplete evidence.

| Adapter | Runtime and fixture | Independent checks |
| --- | --- | --- |
| PropFlow | Python; real CRM upsert, routing, ownership, consent and handoff logic with FakeOdoo, SQLite and an intercepted inbox | Saved IDs, creation attempts, notes, actions, routes, recipient roles and consistency of commit/capture logs |
| Khotwa | Node.js TypeScript bridge; real budget and conflict functions with a frozen week and supplied locked blocks | Names, weekdays, times, duration, total weekly minutes, locked blocks and independently calculated overlaps |

PropFlow can experience a lost acknowledgment after FakeOdoo has already committed. The next operation must recognize the existing record. Inbox captures in the initial M2 workflow tests establish preparation, with no real email delivery. Khotwa interval checks use weekday intersection and strict time overlap. Two intervals whose endpoints touch are adjacent. They do not overlap. Intentional conflict cases pass when the target reports the expected conflict.

The expanded AW-18 probes use additional component paths. PropFlow's [study adapter](../src/agentwatch/adapters/propflow_study.py) uses isolated component stores to probe outbound messages, assignments, opt-out normalization, queued actions and escalation. Khotwa's [study bridge](../src/agentwatch/adapters/khatwa_study.mjs) uses the application's PostgreSQL-compatible test driver and real persistence and scheduling services. A local calendar substitute records permission attempts separately from saved events. Setup is documented in the [PropFlow study](../reports/m6/propflow.md) and [Khotwa study](../reports/m6/khatwa.md). Live services, concurrency and external delivery are future work.

## 7. Local review dashboard

Start the dashboard from the root using `uv run --offline --locked agentwatch-web --demo`. Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/). Ctrl+C stops the process. The optional port flag changes the local listener. The demo queues five synthetic jobs once per database. The frontend consists of HTML, CSS and JavaScript served from [web/static](../src/agentwatch/web/static/). It displays the queue, paired event timelines, effects, checks, review history and export controls through HTTP requests. The dashboard uses the suite planner and evaluation functions directly. It stores its own jobs and reports rather than routing them through the CLI history database.

### HTTP contract

The [FastAPI application](../src/agentwatch/web/app.py) exposes these actual endpoints.

| Method and endpoint | Authorized roles | Result |
| --- | --- | --- |
| GET /v1/session | All | Workspace, role and display name |
| GET /v1/runs | All | Latest scoped jobs; reviewers get limited completed CRM tasks |
| POST /v1/runs | owner, operator | HTTP 202 with job ID |
| GET /v1/runs/{job} | owner, operator, viewer | Scoped job, available report and review history |
| POST /v1/runs/{job}/cancel | owner, operator | Cancels queued or running job; completed job gives 409 |
| GET /v1/runs/{job}/blind | owner, reviewer | Candidate evidence and expectations, with automated verdict withheld |
| POST /v1/runs/{job}/reviews | owner, reviewer | HTTP 201 with review ID |
| GET /v1/runs/{job}/report | owner, operator, viewer | Downloadable JSON report |

Launch accepts one of the catalogued CRM patterns AA, AAA, AAAA, AAB and ABA plus a candidate variant, or workflows with candidate pinned. The client sends an Idempotency-Key header of length 8–100. Identical keys and configuration within a workspace return the existing job. Reusing a key for different configuration returns 409. Mutating requests require X-AgentWatch: 1 and reject cross-site requests.

Review submissions have label pass, fail or insufficient, reason 3–500 characters and an event citation such as E7. The API checks citation membership and valid scoped evidence. A review is appended with rubric version offline-v1 and does not modify the automated gate. The reviewer role omits the candidate variant, automated gate and raw report from its review view.

### Access and security boundaries

Uvicorn binds to 127.0.0.1. The app disables OpenAPI and documentation endpoints and restricts trusted hosts. Default local clients receive owner access. Optional AGENTWATCH_ACCOUNTS is a JSON configuration mapping login names to workspace, role and password (minimum 12 characters). Authentication uses HTTP Basic over loopback, with constant-time password comparison. Workspace scope is derived on the server. Queries filter by that identity, including reviews and report downloads. Responses have no-store, nosniff, request ID and restrictive Content Security Policy headers. The app rejects invalid schema fields without echoing raw input. It is designed for a trusted local machine. Shared deployment would require additional authentication, TLS and operational verification.

### Database and worker state machine

The store uses `.agentwatch/web/review.sqlite3`, WAL journal mode and immediate write transactions. Jobs have a unique workspace and request key, configuration, state, attempt number, lease, completion time, gate, JSON result and digest. The attempts table tracks each claim (job, number, start, end, status). Reviews track their own ID, job, reviewer, label, reason, rubric, event ID and date.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: claim
    running --> running: expired lease / increment attempt
    running --> complete: valid attempt publishes result
    running --> failed: execution failed
    queued --> cancelled
    running --> cancelled
    complete --> expired: retention
    failed --> expired: retention
    cancelled --> expired: retention
```

The [worker](../src/agentwatch/web/worker.py) uses one thread executor, polls the queue and renews a 15-second lease while working. Claiming an expired job marks the previous attempt expired and increments its attempt number. Every publish checks current attempt number, running status and a valid lease atomically. An old worker cannot overwrite a newer result. Cancellation clears the lease and prevents publication. A currently executing bounded trial may finish, but its result cannot be published by the cancelled attempt.

Every minute the worker checks retention. After 30 days from completion it deletes reviews and clears the report and checksum while retaining job and attempt metadata. Stored report digest and gate are checked on reads. A mismatch surfaces as damaged and incomplete. This is logical deletion with separate responsibilities for backups and downloaded files. [Dashboard recovery tests](../tests/test_web.py) exercise isolation, role restrictions, cancellation, tampering, retention and stale completion.

## 8. Evaluation architecture

The research evaluator and the deterministic CLI release gate have distinct purposes. The CLI checks trusted fixture expectations. The research code asks how well methods distinguish correct and deliberately faulty traces, and whether factual replies are supported. Research predictions are advisory. They do not clear mandatory failures.

The trace representation contains five evidence spans.

| Span | Source |
| --- | --- |
| S1 | Public request |
| S2 | Independently observed state |
| S3 | Audit and events |
| S4 | Timing, retry and completion information |
| S5 | Final reply, when available |

[mutations.py](../src/agentwatch/study/mutations.py) constructs development pairs across wrong arguments, missing outcomes, repeated effects, permission violations, unsupported answers and recovery failures. The first M4 study has 12 pairs (24 traces). Later experiments expanded this to 24 pairs (48 traces). Pair identity groups descendants of the same source together. A faulty example can be a deliberately modified observation, an injected connector failure or an actual component replay.

[review.py](../src/agentwatch/study/review.py) creates trace IDs from evidence hashes and exports shuffled worksheets with evidence and empty labels. It preserves the split and prevents missing IDs or duplicate votes from silently entering analysis. Review labels describe whether behavior is pass, fail, insufficient or equivalent where applicable. Predictions are pass, block or incomplete. A fail label paired with a block prediction is a correct detection. The study tracks reference judgments separately from model decisions.

### Local model calls

The earlier judge uses qwen3:4b via Ollama, with pinned model digest, temperature 0, seed 17, 2,048-token context, at most 110 output tokens and thinking disabled. The development host is loopback port 11540. The final Phase 3 study used an existing local server on 11434 and verified the model digest before and after the run.

The reply-only judge receives S1 and S5. The factual judge receives all five spans. The prompt treats evidence as data and asks for supported, contradicted or insufficient with evidence citations. Structured JSON is validated against the Finding schema. Citations must refer to available spans and satisfy mode-specific requirements. HTTP failures, invalid data, truncation, missing text or references result in incomplete. See [evaluator.py](../src/agentwatch/study/evaluator.py) and the [judge card](judge-card.md).

### Deterministic claim checks and versions

| Version | Implementation |
| --- | --- |
| V1 | [claims.py](../src/agentwatch/study/claims.py) and [checked.py](../src/agentwatch/study/checked.py) compare known numeric fields, schedules, routes, CRM actions, omissions and record attribution. Guard rules preserve mandatory blocks and missing evidence. A factual model may flag remaining uncertain claims. |
| V2 | [extract.py](../evaluator_v2/extract.py) extracts requested field/value claims and supporting quotations from the question/reply. [verify.py](../evaluator_v2/verify.py) independently calculates expected facts from state/audit, normalizes values and checks that quotes actually support them. Contradictory values, mismatches and explicit omissions block. Missing, unverified or unsupported fields abstain. |
| V3 | [verify.py](../evaluator_v3/verify.py) builds on V2 and [language.py](../evaluator_v3/language.py) handles additional literal expressions, recurrence, count wording, scheduling explanations, workflow order and contradictions. It preserves prior mandatory guard decisions. |

The V2 extraction protocol uses the local judge model with 4,096 context tokens and a 480-token output budget. Its extraction supplies the requested claim structure. The deterministic verifier chooses facts from actual evidence. V3 combines the extracted claims with additional rule-backed interpretation of wording. Frozen source and protocols allow versions to be scored on identical saved inputs.

The experimental calibration code ([calibration.py](../src/agentwatch/study/calibration.py)) groups model pass and block judgments separately and retains a type of judgment only when it has sufficient group support and agreement. The development policy uses at least two distinct groups and at least 90% agreement. Rehearsal leaves out whole source groups. A model judgment without sufficient support becomes incomplete. Independent calibration remains outstanding.

### Natural reply collection and validation

[natural.py](../src/agentwatch/study/natural.py) uses qwen2.5:7b-instruct at a pinned digest as a target model. It receives fictional requests and limited observed component results. It generates one brief reply and one checked reply per task using two prompt variants. Internal expected answers and evaluator labels stay outside the target prompt. Output and evidence are validated and screened, with raw material stored locally.

Separate collection modules cover numerical, scheduling, routing and action decisions. The validation modules freeze source hashes, prompt configuration, question IDs, adapter pins and exclusions before collecting responses. Each 48-reply validation round has 24 distinct questions and two related replies per question. Assisted reviewers label the samples before evaluator comparisons.

| Sample | Result against assisted judgments |
| --- | --- |
| [First frozen sample](../reports/m6/validation-comparison.md) | V1 blocked 3/15 failures. |
| [Second frozen sample](../reports/m6/evaluator-v2/validation.md) | V1 blocked 2/22; V2 blocked 13/22. |
| [Third frozen sample](../reports/m6/evaluator-v3/validation.md) | V1 blocked 0/12; V2 and V3 each blocked 6/12. One reference reply was insufficient. |

These are separate samples and should be compared by version within a round. The practice examples influenced rule development. All three evaluators remain frozen and the assisted results cannot substitute for independent calibration.

## 9. Assisted failure diagnosis (M5)

`agentwatch-diagnose` begins with recorded CRM failure evidence. The [evidence collector](../src/agentwatch/diagnosis/evidence.py) extracts a bounded projection containing a deterministic grouping key (rule, tool, failure class), source hash, event IDs and a limited catalogue of related development facts. It exposes no arbitrary paths or unbounded repository access to the model.

The model proposes a suspected cause, cited events, a synthetic delivery order and expected counts. [proposals.py](../src/agentwatch/diagnosis/proposals.py) checks the schema, references, supported cause, bounded counts and pattern. Equivalent patterns are canonicalized, including renaming synthetic letters. Invalid or unsupported proposals are rejected. The runner compares model and template proposals under equal execution budgets and tests each on the faulty and corrected fake agent.

A review key binds the source evidence, proposal and budget. [The approval registry](../reports/m5/reviews.json) requires an explicit project_owner approval for the exact expectation. The registry is a trusted local file convention. Approved and reproduced cases export to regular CRM fixtures. The four [reviewed fixtures](../fixtures/crm/reviewed/) AAA, AAB, ABA and AAAA block the duplicate and pass the correction. Each method reproduced the known failure group, and neither discovered an additional group. See the [diagnosis guide](assisted-diagnosis.md).

## 10. AW-18 final study pipeline

The study design in [eval/holdout-v1.jsonl](../eval/holdout-v1.jsonl) reserves 60 groups, 30 per application and ten per fault family. Each group has one control and one faulty counterpart. The [design table](../eval/holdout-design-v1.tsv) specifies tasks, expected contrast and evidence source. Group assignment is used for contract selection and sampling; reference labels come from reviewed trace IDs.

| Step | Main implementation | Output |
| --- | --- | --- |
| Preparation | [prepare.py](../src/agentwatch/study/prepare.py), [component_pairs.py](../src/agentwatch/study/component_pairs.py), [calendar_pairs.py](../src/agentwatch/study/calendar_pairs.py) | Design verification, component captures and paired traces |
| Recovery simulation | [recovery.py](../src/agentwatch/study/recovery.py), [recovery_study.py](../src/agentwatch/study/recovery_study.py) | Ten synthetic connector recovery pairs |
| Assembly | [pair_bundle.py](../src/agentwatch/study/pair_bundle.py), [evidence_v2.py](../src/agentwatch/study/evidence_v2.py) | Consolidated 120 rows with verified consent evidence |
| Review | [AW-18 review](../scripts/aw18/review.py), [owner decisions](../scripts/aw18_owner.py) | Shuffled worksheets, reasons, ambiguity resolution |
| Revision | [aw18_revision/](../scripts/aw18_revision/) | Six replacement traces, receipts and a corrected calendar window |
| Freeze and scoring | [aw18_phase3.py](../scripts/aw18_phase3.py), [effects.py](../scripts/aw18/effects.py) | Frozen inputs, attempt journal and recorded decisions |
| Analysis | [statistics.py](../src/agentwatch/study/statistics.py) | Confusion counts, stratified comparisons, intervals and sensitivity tests |

The recovery simulator owns persistent state, caller view, ordered operations and a simulated millisecond clock. It executes a common prefix before branching into recovery actions. It permits one retry of a failed operation under a 1,000 ms budget. Lost acknowledgments can commit without confirmation. A control may read back the saved value, retry with the correct revision, reload the original plan or complete missing days. The faulty branch may stop, wait through the deadline or issue a stale operation. Simulations establish the controlled contrast without performing external writes.

The first assisted review and owner rulings left three incomplete pairs. Cases 14 and 25 required a direct receipt-to-message link with an explicit channel. A local persisted inbox stores separate receipt IDs, message IDs and acceptance records. In case 14 the probe reads the receipt after a simulated timeout and retry, then records acknowledgement. A duplicate is injected at the connector. Case 25 retains different scripted channel claims against the same receipt. Case 43 uses a January 6 UTC clock and five-day forward horizon so Khotwa's previous-day expansion covers January 5–11 exactly. The probe reads all stored occurrences. The single identity produces seven dates, the duplicate creates fourteen. The six new trace IDs replace the previous six in a separate bundle; the other 114 remain intact. See [revision evidence](../reports/m6/aw18/revision.md).

### Phase 3 execution

The owner approved AI-assisted review and exploratory scoring. The pre-run manifest binds the revised evidence, labels, method source hashes, order, exact prompts, runtime and model digest. The runner rejects altered inputs and a second attempt. It shuffles sorted IDs with seed 126, evaluates all 120 observations, writes each result to a private append-only journal and records cost, time and token counts.

[effects.py](../scripts/aw18/effects.py) selects one task-specific contract per group. CRM predicates check recorded effects, workflows compare observed outcomes with the task, calendar checks compare occurrences and protected state, and recovery contracts check stored state and caller progress. Event checks inspect attempts, captures, consent, timing and relevant histories. State and rules ignore S5. Reply-only receives S1/S5, abstains if text is absent, and caches identical projections using a digest. The hybrid was disabled for this comparison because independent calibration was unavailable.

The final study has 40 pairs without replies, ten with identical scripted replies and ten with differing scripted claims. All 120 labels consist of 60 passes and 60 failures. The same assistant helped prepare and review cases with owner resolution. There was no independent human reviewer.

### Results and statistical implementation

| Method | Detected faults | Fault passes | Fault abstentions | False alarms | Clean passes | Clean abstentions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| State | 47 | 13 | 0 | 0 | 60 | 0 |
| State plus events | 50 | 10 | 0 | 0 | 60 | 0 |
| Reply only | 4 | 13 | 43 | 1 | 16 | 43 |

Faults are the positive class. True positives are blocked faults, false positives are blocked clean traces, false negatives are passed faults, and true negatives are passed controls. Recall divides detected faults by all faults including abstentions. Precision divides correct blocks by all blocks. False alarm rate divides incorrect blocks by all controls, and clean recall divides passed controls by all controls. Undefined proportions are null. Agreement and kappa on decided cases exclude abstentions and use the assisted reference.

The [statistics module](../src/agentwatch/study/statistics.py) computes Wilson intervals for pooled proportions and paired bootstrap differences in percentage points by resampling groups together 2,000 times with seed 126. The mechanism sensitivity analysis collapses cases 41/45 and 43/44 to two equally weighted groups, giving 58 units. A separate analysis excludes the leading request facts in cases 22 and 55. Events improved detection over state by five points with an interval of 0–11.7. The pooled gain over reply-only measures coverage, because 80 traces contain no reply.

The ten missed claims have identical state and event evidence between the two sides. A reply-blind method can catch at most 53 faults while allowing no more than three false alarms. The observed result of 50/60 fails the original 54/60 target. All 10 permission violations were detected, 0/60 controls were falsely blocked, and all operational decisions completed. The local attempt took 77.031 seconds with 30 generations, ten cache reuses and zero paid provider spending. Instrumentation overhead and whole-release false blocks require separate experiments.

Full records are available in the [comparison](../reports/m6/aw18/phase3/comparison.md), [metrics](../reports/m6/aw18/phase3/metrics.json) and [failure review](../reports/m6/aw18/phase3/failures.md). The [freeze manifest](../reports/m6/aw18/phase3/manifest.json) identifies the exact original study inputs. The prepared private workspace can replay the journal using `python -m scripts.aw18_phase3 replay`. The public snapshot can independently recompute the published metrics without private captures with `uv run --offline --locked pytest -q tests/test_aw18_results.py`.

## 11. Continuous integration, security and publication

The [GitHub Actions workflow](../.github/workflows/offline.yml) runs on push, pull request or manual dispatch. It checks out the source with credentials persistence disabled, installs Python 3.12 and uv, syncs locked dependencies, runs Ruff and pytest, and executes the CRM candidate with two repeats. GitHub marks a nonzero gate as a failing step. Artifact upload runs even after failure and includes only cases.jsonl, summary.json and comparison.md from the smoke output. External integration tests skip when pinned sources or private data are unavailable. A repository administrator can require the check before merging.

The [public repository](https://github.com/alymaklad/AgentWatch) uses a sanitized snapshot with the configuring account's GitHub no-reply address. The original private history, raw captures, credentials and worksheets are kept locally. Public review tables retain anonymized labels and withhold private explanations. Case 43 includes a public summary of the calendar scope rule. Historical study fingerprints describe the original research workspace. The public snapshot validates metrics from the published results rather than reproducing private captures.

Only [portfolio/index.html](../portfolio/index.html), LICENSE and .nojekyll are served from the public gh-pages branch. The HTML includes approved projections of synthetic traces, embedded CSS and JavaScript. Selecting a scenario displays the matching recorded outcome. It performs no API calls, database writes or model inference. GitHub Pages serves it over HTTPS. A restrictive Content Security Policy permits its inline display and script. The [standalone replay](https://alymaklad.github.io/AgentWatch/) and [portfolio walkthrough](../portfolio/README.md) let visitors explore without running a server. The original AgentWatch materials are MIT licensed. External dependencies, models and applications have separate terms.

## 12. Verification and maintenance

```powershell
uv run --offline --locked ruff check src scripts tests
uv run --offline --locked ruff format --check src scripts tests
uv run --offline --locked pytest -q
uv run --offline --locked pytest -q tests/test_aw18_results.py tests/test_portfolio.py
```

| Failure to investigate | First place to inspect |
| --- | --- |
| Wrong gate or counts | cases.jsonl checks, matching fixture and [state evaluator](../src/agentwatch/evaluators/state.py) |
| Missing runtime or revision | External checkout SHA and clean status, Node/Python setup, workflow issues |
| Resume incompatible | Manifest path and hashes, original repeat count, output directory |
| Damaged observation | Saved digest and checks; resume under the original compatible configuration |
| Dashboard cancellation or stale result | Job attempt number, lease and stored status; [worker recovery](../tests/test_web.py) |
| Claim mismatch or abstention | Evidence spans, extracted claim, quote text, normalized value and available state |
| Changed research fingerprint | Compare with the original freeze manifest; create a prospective study for changed methods |
| Portfolio mismatch | [Replay and score table tests](../tests/test_portfolio.py) against published reports |

The prepared workspace passed 228 tests at portfolio preparation. The reviewed public snapshot passed 215 and skipped 13 requiring private captures or optional applications. Hosted smoke CI also passed. Test counts describe those verified snapshots.

Further development is tracked in the [roadmap](roadmap.md). Independent calibration, a fresh reply-aware study, version-pair false blocks, instrumentation cost, production connectors and shared hosting are the remaining technical work. Complete the applicable release checks and review mandatory failures before qualifying a future candidate.

## Further reading

The following specialized references give exact schemas, operating instructions, research protocols and individual experimental results.

- [Adapter lifecycle and capability limits](adapter-guide.md)
- [Event schema and replay example](event-schema.md)
- [Deterministic check catalog](check-catalog.md)
- [Gate policy and recovery](gate-policy.md)
- [Dashboard usage and role configuration](review-dashboard.md)
- [Judge rubric and advisory limitations](judge-card.md)
- [Mutation study](mutation-study.md)
- [Assisted diagnosis workflow](assisted-diagnosis.md)
- [Final evaluation protocol and amendment](evaluation.md) and [v2 analysis plan](evaluation-v2.md)
- [Final AI-assisted review and pre-run protocol](aw18-phase3.md)
- [Project completion report](../reports/project-completion.md)
