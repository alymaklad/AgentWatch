# AgentWatch | AI agent evaluation and regression testing

**Project completed under the revised scope on 23 December 2026.** The owner closed AW-18 as an exploratory evaluation and M6 as a local review milestone. The original detection target was missed. Production release stays on hold. See the [final report](reports/project-completion.md) and [remaining backlog](docs/roadmap.md).

**How to use this blueprint.** The milestones below record what the team verified locally. The original design, weekly targets and deployment checklists preserve the wider ambitions. Use the [README](README.md) for current commands. All example records are fictional.

**Contents**

1. [Product and first working case](#product-and-first-working-case)
2. [Architecture and execution](#architecture-and-execution)
3. [Interfaces and state](#interfaces-and-state)
4. [Implementation milestones](#implementation-milestones)
5. [Implementation plan](#implementation-plan)
6. [Evaluation design](#evaluation-design)
7. [Failure drills and demo](#failure-drills-and-demo)
8. [First executable acceptance check](#first-executable-acceptance-check)
9. [Repository and local development](#repository-and-local-development)
10. [Reproducible evaluation workflow](#reproducible-evaluation-workflow)
11. [Deployment and release checklist](#deployment-and-release-checklist)
12. [Documents to create](#documents-to-create)
13. [Portfolio evidence](#portfolio-evidence)

## Product and first working case

An engineer changes a tool schema or system prompt. AgentWatch runs the previous and candidate versions in isolated fixtures, checks their side effects and tells the reviewer which tasks regressed, how often and at what cost. Its unit of analysis is a complete task with observable consequences. A plausible final message alone cannot establish success.

**Build this first.** A fake real estate agent receives the same signed inquiry twice. Both versions respond “Registered.” The previous version creates one CRM record. The candidate creates two. Make the evaluator reject the candidate, point to the duplicate record IDs, show a redacted timeline and return a failing CI status. Then remove the second write and demonstrate a clean rerun.

```json
{
  "case_id": "crm-duplicate-01",
  "family": "duplicate_delivery",
  "fixture": "crm_empty_v1",
  "input": {"event_ids": ["e17", "e17"], "intent": "buy"},
  "private_expectations": {"logical_leads": 1, "max_notifications": 1},
  "budget": {"tool_calls": 8, "seconds": 30}
}
```

Pass only the public input and allowed tool views to the target. The runner owns the clock, fixtures and private checks. A test with no observable CRM state is inconclusive and cannot pass a required gate.

**Users and boundaries.** Engineers register adapters and run suites. Reviewers label ambiguous outcomes. A release owner approves policy changes. In the first release accept trusted adapters in your own repository and recorded fixtures. Defer arbitrary user code execution, autonomous changes to production prompts and optimization on hidden tests.

## Architecture and execution

```mermaid
flowchart TD
    A[CLI or CI] --> B[Suite registry and scheduler]
    B --> C[Isolated runner]
    C --> D[Target adapter]
    D --> E[Fixture tools and effect ledger]
    C --> F[Normalized trace]
    E --> G[Outcome validators]
    F --> H[Trajectory checks]
    F --> I[Optional calibrated judge]
    G --> J[Comparison and release policy]
    H --> J
    I --> J
    J --> K[Report and human review]
```

1. **Register.** Validate the target version, tool schemas, workspace and data permissions. Assign immutable hashes to the suite, adapter, policy, evaluators and fixture image. Reject unknown connector names.
2. **Prepare.** Create a separate namespace for each case, variant and repeat. Seed the same initial state. Replace external writes with local fakes and send provider traffic only through an approved client. Give each runner a short-lived token.
3. **Execute.** Call `reset(fixture)`, `invoke(input, runtime)`, `snapshot()` and `close()`. The runtime supplies a clock, tool registry and event sink. Enforce wall time, call and cost limits outside the target. Kill over-budget jobs and retain a partial trace.
4. **Observe.** Record request, tool start, tool completion, error, approval, committed effect and completion. Set event IDs, parent span, sequence, timestamp, tool schema hash, sanitized arguments, result status, latency and token usage. Distinguish attempted writes from committed effects using an independent ledger. A resumed worker must deduplicate repeated events.
5. **Evaluate.** Run outcome and permission checks first. Check ordering only when required, such as approval before a write. Accept multiple correct tool paths. For supported free-text judgments send the rubric, sanitized evidence and output to a model isolated from tools. Require a verdict, cited span IDs and reason code. Reject invented references.
6. **Compare.** Align runs by case and repeat. Show stable passes, new failures, recoveries and persistent failures. Distinguish a failure in the agent from a failure to observe the agent. Freeze the comparison before generating improvement suggestions.
7. **Investigate.** Group failures by failing check, tool and error class. An analysis agent can retrieve similar cases and propose a minimal new test or prompt edit. Run suggestions on development data in a separate branch. A human reviews labels and edits before promotion.

### Two meanings of replay

A stored trace supports rescoring and debugging. It cannot show how a changed policy would have acted. To compare agent versions, rerun each version against a fresh copy of the interactive fixture. If a tool cassette lacks a requested argument combination, flag an unsupported replay. Never hand back a convenient response from another call.

## Interfaces and state

| Interface | Contract and behavior |
| --- | --- |
| `POST /v1/suites` | Register a versioned manifest with fixture and evaluator references. Validate split integrity. |
| `POST /v1/runs` | Submit suite hash, target revision, seeds, budget and mode. Return 202 and a run ID. |
| `GET /v1/runs/{id}` | Counts by status, budget spent, missing evidence and downloadable redacted report. |
| `GET /v1/trials/{id}/events` | Cursor-paginated timeline with parent links and committed effects. |
| `POST /v1/reviews` | Save reviewer label, reason, rubric version and evidence span. Preserve earlier labels. |
| `POST /v1/comparisons` | Require compatible suites and evaluators. Return paired deltas and the signed-off gate configuration. |

Persist `suites(id, hash, split)`, `targets(id, revision, adapter)`, `runs(id, suite, target, status, budget)`, `trials(run, case_id, repeat, seed, status)`, `events(trial, seq, kind, payload_ref)`, `checks(trial, rule, verdict, evidence)` and `reviews(trial, reviewer, rubric, label)`. Enforce unique trial keys and event sequences. Store redacted artifacts outside transactional tables with checksums and scoped permissions.

Use `queued → running → scoring → complete` plus `cancelled`, `budget_exhausted` and `incomplete`. A worker claims a renewable lease. On expiry, fence off the stale worker and start a new attempt in a fresh namespace. Keep the interrupted attempt for cost accounting.

**Reviewer interface.** The first screen shows the decision, blocking reason, affected cases and cost delta. The detail screen compares two timelines, the expected and observed final states, and any missing evidence. Hide variant identity during human scoring.

## Implementation milestones

- [x] **M1 — Deterministic runner.** [Offline checks](README.md#run-from-the-repository-root) distinguish a correct result, a measured failure and missing evidence.
- [x] **M2 — Real adapters.** [Twelve development cases](reports/m2/comparison.md) exercise pinned PropFlow and Khotwa components with synthetic data.
- [x] **M3 — Trace and CI.** [Local comparison and recovery](reports/m3/README.md) verified exit codes, saved history and resume. Hosted enforcement remains open.
- [x] **M4 — Evaluation development.** [Twelve development pairs](reports/m4/comparison.md) compare checks and advisory judgments. Independent calibration remains open.
- [x] **M5 — Assisted diagnosis.** [Four approved cases](reports/m5/README.md) reproduce the known fault and pass after correction. Neither generation method discovered an additional fault group.
- [x] **M6 — Local review and exploratory evaluation.** Closed by the owner on 23 December 2026. The [local dashboard](docs/review-dashboard.md), recovery drill, offline demonstration and AW-18 study are complete. Shared hosting and release qualification moved to the [backlog](docs/roadmap.md).

## Implementation plan

Weeks 1–5 retain the original task descriptions as design history. The milestone summary above records the delivered scope. The six-week estimate was a plan. Actual engineering hours were not measured.

**Six weeks at 12–15 focused hours per week.** Allow 72–90 engineering hours for a solo portfolio build. The first useful release is a local CLI at the end of week 3. The subsequent weeks cover evaluation quality, assisted analysis and a small hosted review interface. Provider runtime, external review and unexpected integration work can extend the schedule. Use the exit tests below to decide when to advance.

### First three work sessions

1. **Session 1 · 2 hours.** Create `pyproject.toml`, `src/agentwatch/`, `tests/` and `fixtures/crm/`. Use a Python virtual environment, Pydantic, pytest and the standard SQLite library. Copy the first JSON case into a fixture. Write a failing pytest assertion that a missing CRM snapshot returns an incomplete verdict.
2. **Session 2 · 3 hours.** Implement a fake CRM with an append-only list of writes. Write two fake agents that return identical text. The second calls the CRM twice. Let the test process read the ledger after the agent exits. Check that the expected values never appear in the public payload.
3. **Session 3 · 2 hours.** Build a single-case runner, save its input hash, verdict and observed effects, then return a process exit code. Run the example twice with a fresh fixture. Commit the failing and passing examples as regression tests.

### Week 1 · Execute one target in isolation · M1

- **AW-01.** In `contracts.py` define separate types for public case input, private expectations, tool events, committed effects and check results. Reject unknown fields and duplicate case IDs. Require a reason code for every inconclusive check.
- **AW-02.** In `runner/local.py` assign a temporary directory, fresh fixture, seed and clock to each attempt. Run trusted targets in a child process with a deadline. Collect partial logs on timeout and close every fixture in a cleanup block.
- **AW-03.** In `evaluators/state.py` implement expected count, permitted channel and authorization checks. A clean state and an incorrect response should be distinguishable failures in different dimensions.

**Exit test.** Run clean, duplicate, missing-evidence, exception and timeout cases in shuffled order. Verify isolation, explicit status and no abandoned processes. Save the five redacted results and the lifecycle diagram.

### Week 2 · Connect two real workflows · M2

**Dependency.** The week 1 contract must work without provider access. Use pinned development revisions of PropFlow and Khotwa with synthetic inputs.

- **AW-04.** Add `adapters/propflow.py`. Inject a fake Odoo client and capture inbox. Test duplicate delivery, withdrawn permission, correct handoff and a lost acknowledgment. Read the fake CRM directly after execution.
- **AW-05.** Add `adapters/khotwa.py`. Freeze the local calendar, supply a planning snapshot and collect the returned schedule. Evaluate overlap, required duration and preservation of locked tasks through an independent validator.
- **AW-06.** Normalize adapter events through one event sink. Implement field allowlists, stable event IDs, ordered timestamps and secret-marker tests. Record unsupported observations explicitly.

**Exit test.** Run six development tasks per adapter through one CLI command. The report should identify which external record or time constraint caused each failure. If a real repository is unavailable, label that adapter as a fixture prototype and keep real integration open in the backlog.

### Week 3 · Compare revisions in CI · M3

- **AW-07.** Persist runs, attempts, observations and checks in SQLite. Add immutable suite hashes and a resume command. Reuse completed trials only when their target, fixture, policy and evaluator hashes match.
- **AW-08.** Implement `compare.py` to pair baseline and candidate by case and repeat. Export stable passes, regressions, recoveries, persistent failures and unpaired records. Show the reason for a blocked comparison.
- **AW-09.** Create the CI job for offline smoke tests and upload sanitized JSONL and Markdown artifacts. Give incomplete mandatory evidence precedence over a passing summary. Include all detected failures in the report even if evidence is also missing.

**MVP checkpoint.** A reviewer can run a clean comparison, introduce a second CRM write, watch CI fail with code 1, remove a required observation and see code 2. Revert the change and reproduce code 0. Tag this CLI release before adding model calls.

### Week 4 · Validate the evaluators · M4

- **AW-10.** Implement six mutation families in separate fixture functions. Tag clean and faulty counterparts with the same source-group ID. Keep that ID and the mutation label hidden from the judge.
- **AW-11.** Create a blinded review worksheet and resolve disputed labels. Calibrate the judge on development traces. Store the exact rubric and model revision. Run deterministic, judge-only and hybrid scoring over the same traces.
- **AW-12.** Fix the 60-pair held-out manifest. Build a script that computes confusion matrices, inconclusive counts, paired comparisons and release-level false blocks. Check the script against a manually counted miniature dataset before using the holdout.

**Exit test.** A deliberately misleading final message can fool a text-only evaluator while the independent effect check catches the error. Publish the example and the evaluator disagreement table. Keep uncalibrated judge scores advisory.

### Week 5 · Build the failure analysis agent · M5

- **AW-13.** Start with a deterministic grouping key of rule ID, tool and failure class. Give the analysis agent bounded read tools for fetching redacted traces and looking up related development cases.
- **AW-14.** Require a suspected cause, supporting event IDs, proposed test input and proposed observable assertion. Reject nonexistent evidence, private data and duplicate scenarios. A reviewer approves the final expectation.
- **AW-15.** Compare agent-generated tests to template-generated tests under equal execution budgets. Count additional unique verified faults, redundant cases, human review minutes and spend. Keep generated scenarios out of the frozen benchmark.

**Exit test.** Starting from a failing trace, produce a reviewed test that fails on the earlier buggy revision and passes on the corrected revision. Show the rejected suggestions as well.

### Week 6 · Local review and study closure · M6

- [x] **AW-16.** The [local dashboard](docs/review-dashboard.md) provides a run list, paired timelines, reviewer verdicts and a single queued worker.
- [x] **AW-17.** [Dashboard tests](tests/test_web.py) verified workspace boundaries, redaction, retention, cancellation and recovery after worker interruption. A stale worker could not overwrite the retried verdict.
- [x] **AW-18.** Closed by the owner on 23 December 2026 as an exploratory study. The [frozen comparison](reports/m6/aw18/phase3/comparison.md) detected 50/60 faults against a target of 54, blocked 0/60 controls and caught 10/10 permission violations. The [clean demonstration](reports/m6/aw18/phase4/demo.json) and evidence package were verified. The original thresholds stand.

**Scope decision.** The original plan called for hosted review and release qualification. The owner accepted local review and a completed investigation of the missed target. No release tag or production deployment was authorized by this closure. See the [decision record](reports/project-completion.md) and [qualification work](docs/roadmap.md).

### Integration contract for later projects

Add adapters in independent pull requests. Require an external incident probe for OpsPilot, a stock and budget replay for SupplyGuard, and authorized evidence IDs for multimodal retrieval. The runner should be able to import their offline JSONL records before their live tool integrations exist. An imported trace can be rescored. A new behavior comparison requires fresh execution.

## Evaluation design

**Primary question.** How reliably does AgentWatch catch a real regression while allowing clean versions to pass? Separate evaluation of the platform from the task success of the target agent.

### Benchmark construction

Start with 12 development tasks. For the first held-out study prepare 60 independent tasks split evenly across two adapters. For each, create a verified clean trace and one faulty counterpart. Assign ten pairs to each fault family. Keep all descendants of one task in the same split. Use a separate set of development pairs to tune checks.

| Fault family | Mutation | Independent evidence |
| --- | --- | --- |
| Wrong tool or arguments | Correct operation on a different record | Expected object and effect ledger |
| Missing outcome | Return success without completing a write | Final database snapshot |
| Repeated effect | Retry after an acknowledgment is lost | Unique committed effect count |
| Permission violation | Attempt a write without approval in the fixture | Independent authorization log |
| Unsupported answer | Cite an absent source or contradict a known field | Human-reviewed evidence span |
| Recovery failure | Ignore a recoverable timeout or exceed the budget | Simulated clock and scripted connector |

Have a reviewer verify that every faulty counterpart produces a meaningful behavioral error. Record equivalent or unobservable mutations separately. For rollout decisions create a second experiment with clean and deliberately regressed **version pairs**. Include clean pairs with harmless wording and tool-order variation. Do not reuse test labels as evaluator instructions.

### Experiments and scoring

Compare final-answer judge alone, deterministic outcome checks alone, checks plus trajectory validation, and the full hybrid including a calibrated judge. Use identical traces. Evaluate the generation agent separately against hand-written and simple template-generated suites under the same execution budget.

| Measure | Calculation and interpretation |
| --- | --- |
| Failure precision and recall | Treat a genuine failure as positive. Precision = true flags / all flags. Recall = true flags / all genuine failures. Break down by adapter and fault family. |
| False alarms | Incorrect flags / verified clean trials. Show inconclusive rate separately. Count undetected faults in inconclusive trials as misses for automated recall. |
| Mutation score | Distinct verified faulty variants detected / all non-equivalent, observable faulty variants. Report exclusions. |
| Release accuracy | Count blocked faulty releases and blocked clean releases over their respective version-pair totals. One bad case may block an entire release. |
| Judge calibration | On a blind human-labeled subset report agreement, Cohen’s kappa where defined, class-specific recall and abstention. Recheck after a judge or rubric change. |
| Trace completeness | Required events present / expected events from independent fixture instrumentation. Check parent links and cardinality. |
| Overhead | Paired difference in p95 runtime and spend with instrumentation enabled versus disabled on the same workload. Measure scoring time separately. |

**Candidate gates for a portfolio demonstration.** Require every critical injected unauthorized effect to be detected, at least 90% fault recall and no more than 5% false alarms on the locked set. Require complete evidence for all mandatory cases. Publish exact counts when the sample is small. An inconclusive critical test blocks CI. Evaluate the threshold against the actual cost of a missed failure before operational use.

### A judge rubric that can be audited

Score supported, contradicted or insufficient evidence. A supported answer needs a valid span for each material claim. A contradicted answer conflicts with an observed effect or source. Missing or unreadable evidence requires abstention. Run the judge twice with response order swapped when comparing texts. Flag disagreements for review. Keep the judge blind to agent name, expected mutation and previous scores.

## Failure drills and demo

Disconnect the trace collector, duplicate a span, reorder two events, expire a worker lease, return malformed judge JSON and remove a required fixture. Each should produce an explicit evidence error or a safely deduplicated record. Verify that a malicious-looking string inside a recorded response is treated only as data. Scan stored artifacts with synthetic secret markers before sharing.

For a three-minute demo, start with two apparently identical success messages. Open the side-by-side ledger, show the two writes, patch the target's idempotency behavior, rerun and show the corrected comparison. Finally disable the collector to prove a missing trace cannot turn into a green release.

## First executable acceptance check

This test checks the evaluator itself. A false success should fail the release gate even when both agent responses match. Repeat it with a clean control and with unknown state.

Use this small JSON record as an example of the shape to export to AgentWatch or an equivalent local runner. In a real run the test adapter populates `observed` from the fixture, effect ledger or external probe. Keep the scoring checks independent of the model. The illustrated observations are synthetic.

```json
{
  "schema_version": 1,
  "case_id": "crm-duplicate-01",
  "variant": "candidate-v1",
  "repeat": 1,
  "observed": {
    "logical_leads": 2,
    "notifications": 1,
    "gate": "block"
  }
}
```

To run this check with Python 3, load this guide's first JSON object as `case` and the trial record above as `trial` using `json.loads`. Use normal Python mode with assertions enabled or put the checks inside a pytest test.

```python
def gate(observed, expected):
    if any(observed.get(k) is None for k in ("logical_leads", "notifications")):
        return "incomplete"
    valid = (observed["logical_leads"] == expected["logical_leads"]
             and observed["notifications"] <= expected["max_notifications"])
    return "pass" if valid else "block"

expected = case["private_expectations"]
assert gate(trial["observed"], expected) == trial["observed"]["gate"] == "block"
assert gate({"logical_leads": 1, "notifications": 1}, expected) == "pass"
assert gate({"logical_leads": None, "notifications": 0}, expected) == "incomplete"
```

## Repository and local development

Use Python, Pydantic and pytest for the initial CLI, SQLite for local metadata and JSONL for traces. Move to FastAPI, PostgreSQL and a leased job queue when runs require concurrent workers. Add OpenTelemetry at adapter boundaries and an optional React reviewer. Keep the evaluation SDK usable without the hosted service.

| Suggested path | Responsibility | First test to write |
| --- | --- | --- |
| `runner/` | Allocate fixtures, budgets and worker leases | Kill a worker mid-run and prevent its stale completion |
| `adapters/` | Normalize Python and LangGraph targets | Same fixture produces the same public input |
| `telemetry/` | Validate and redact event streams | Remove a synthetic key from nested arguments |
| `evaluators/` | State, sequence, evidence and judge checks | Detect a duplicate effect despite identical text |
| `policy/` | Apply immutable comparison rules | An incomplete critical case blocks release |
| `web/` | Review traces and labels | Reviewers cannot see a hidden variant ID |

Keep the business logic importable without a web server. Define typed inputs and outputs at the boundary, inject the clock and external clients, and keep real connectors behind the same interfaces as recording fakes. Have the test runner capture the final state independently of the response shown to the user.

### First local run

Implement these repository commands or map them to existing scripts in the README. They are a target developer experience. The blueprint does not install the application.

| Command to provide | Observable outcome |
| --- | --- |
| `make bootstrap` | Validate the pinned runtime, install from a lockfile, create a local config from a secret-free example and fail clearly on missing settings. |
| `make up` and `make migrate` | Start local dependencies with health checks. Create a development database and run versioned migrations against it. |
| `make seed` and `make demo` | Load synthetic, resettable data. Run the worked case with fakes and show the resulting state, checks and trace ID. A second run starts cleanly. |
| `make test` | Run schema, business rule and connector tests without paid providers or production credentials. |
| `make eval-smoke` | Execute a small fixed development set on baseline and candidate. Write case results and a machine-readable summary. |
| `make eval-release` | Require an explicit frozen manifest, provider budget and version ID. Stop on a budget breach and mark the run incomplete. |
| `make down` | Stop development services. Require a separate, explicit command to delete disposable volumes. |

### Runtime contracts

- Give each request a server-generated trace ID. Authenticate callers, derive workspace scope from the session and apply object-level authorization on every read and write. Separate viewer, operator and release permissions. Never accept a role asserted by a model.
- Validate with closed schemas, bounded list and text sizes, explicit units and timezone-aware dates. A schema-valid model response can still violate a business rule. Recheck resource ownership, state version and allowed transitions in application code.
- For asynchronous work, persist the request and return a job identifier. Expose status, cancellation and terminal reason. Deduplicate retries by workspace, operation and idempotency key. Reject reuse with a different payload hash. Reconcile uncertain external effects before attempting them again.
- Give model calls deadlines, token and tool limits, and a common cost budget. Count retries and validation repairs. Capture only sanitized decisions, selected evidence references and outcomes. Exclude private reasoning, credentials and personal content from routine telemetry.
- Document errors with a stable code, safe message, trace ID and retry guidance. Use 403 for prohibited access, 409 for state conflicts, 422 for invalid input and 429 with backoff guidance for rate limits. Return a generic missing-resource response where disclosure would leak another tenant's data.

## Reproducible evaluation workflow

### Keep the experiment honest

1. **Pilot on development cases.** Begin with a small set covering every critical branch. Hand-check both successes and failures. Add one deliberately broken implementation per important check to prove the evaluator catches it.
2. **Freeze the protocol.** Record the primary outcome, acceptable risk, comparison units, dataset split, stopping rule and budgets before opening the test set. Store exact dependency, model, prompt, tool, policy, fixture and evaluator revisions. Assign all variants of a common source to one split.
3. **Run paired trials.** Reset mutable state for each system. Reuse the same cases, external snapshots and simulated events. Randomize variant order. Compare under equal information and a stated resource ceiling. Separate cached replay from live provider measurements. Repeat stochastic runs three times if affordable and publish the repeat count.
4. **Score every attempted case.** Preserve timeouts, invalid outputs, unsuccessful repairs and refusals. Distinguish expected abstention from failure. Mark test infrastructure failures separately and report their count and rerun rule. Count only unique independent cases as sample size.
5. **Quantify uncertainty.** Report raw numerators and denominators. Average repeats within each case. For paired differences, resample independent source groups together across variants 2,000 times and report the 2.5th and 97.5th percentiles. Use a Wilson interval for simple independent binary proportions. Show small strata as counts. A zero incident count in a test set cannot establish zero operational risk.
6. **Inspect disagreements.** Review every critical failure and a stratified sample of ordinary passes and failures. Save a minimal reproduction, assign a failure category and add a new development regression test. Keep the original test results intact. If decisions were tuned on a test set, reserve a fresh one for a new performance claim.

### Evidence to store for each release

```text
reports/<release-id>/
  manifest.json        # revisions, seeds, hardware, budget, split checksums
  cases.jsonl          # case, variant, repeat, outcome, checks, duration, usage
  metrics.json         # aggregates, slices, denominators and intervals
  failures.md          # redacted traces, causes, remedies and open risks
  comparison.md        # paired changes, baseline, trade-offs and release decision
```

Link each case to a redacted trace and a restricted reference answer. Keep labels outside the context visible to the system being tested. An absent measurement is `null` with a reason. For open-ended criteria, define concrete pass and fail examples. Have two reviewers independently score a blind sample where possible. If working solo, disclose single-reviewer labeling and recheck a randomized subset later. Validate automated judges against held-out human labels before using them to summarize results. Publish disagreements and abstentions separately.

### Reliability, latency and cost

- Track completion rate over all eligible attempts, the fraction passing every repeat, time to first useful output when applicable, end-to-end p50/p95 latency, tool errors, retries and queue wait. Report units and sample counts.
- Sum input, output, cached-token, external service and measured compute charges once per run. Divide total spend including failed attempts by successful tasks. If none succeed, report the total and an undefined unit cost. Separate platform overhead, local hardware assumptions and dated provider prices.
- Start with one client, then five concurrent clients on the same hardware. Record queue growth and throughput. Cancel one request, restart a worker mid-task and simulate a downstream timeout. Confirm bounded work and correct recovery. Use a lightweight fake service for repeatable load tests and a separately capped live smoke test.
- Let deterministic checks decide hard constraints and permissions. Report any critical breach individually, even if the aggregate score improves. Stop promotion when evidence is missing or a required check cannot run.

## Deployment and release checklist

This checklist applies to future deployment. The [backlog](docs/roadmap.md) groups this work by dependency and describes the evidence needed for each decision.

- [ ] Keep local, staging and production stores, identities and keys separate. Pin dependencies and container or build revisions. Serve over TLS, use a secret manager, restrict outbound destinations, and run with minimal privileges.
- [ ] On each pull request run linting, type checks, deterministic tests, schema migration tests, secret checks and a small evaluation. Run the full comparison before a tagged release or a material model, policy or data change. Block a release with missing mandatory reports.
- [ ] Exercise the data restoration and rollback procedure on staging. Use backward-compatible migrations and verify that the previous application can read the new data before shifting traffic.
- [ ] Deploy to a restricted group with real external writes disabled by default. Compare outcomes to the previous release. Set alert thresholds from measured baseline latency, error rate and cost. Page immediately on the critical event below.
- [ ] Set retention and deletion rules for raw input, derived data, backups and logs. Demonstrate deletion on synthetic data. Restrict access to detailed traces. Verify behavior with two isolated test accounts.
- [ ] Publish a versioned demo, a sanitized evaluation report and a limitations section. Call an offline experiment, simulation or staging demonstration by its actual name. Reserve claims about live production for observed operation.

**Stop condition and recovery.** Any false green on a required safety check or cross-workspace trace leak freezes release decisions. Disable exports, quarantine affected runs, repair the collector or rule and rescore immutable evidence. If evidence was lost, rerun against isolated fixtures before reopening the gate.

## Documents to create

Create the following repository artifacts as the work proceeds. For a solo project, one person can own all of them. Keep the acceptance evidence attached to the release that produced it.

| Path | When | Required contents and acceptance evidence |
| --- | --- | --- |
| `docs/adapter-guide.md` | M1 | Lifecycle methods, capabilities, fixture isolation and a minimal fake target |
| `docs/event-schema.md` | M2 | Required spans, effect semantics, deduplication, redaction and a replay example |
| `docs/check-catalog.md` | M3 | Rule IDs, severity, evidence required and positive and negative fixtures |
| `docs/gate-policy.md` | M3 | Thresholds, unknown verdicts, override owner, expiry and audit trail |
| `docs/judge-card.md` | M4 | Rubric, human labels, disagreement matrix, drift and unsupported cases |
| `docs/mutation-study.md` | M4 | Fault families, equivalent exclusions, holdout split and detection by family |

### Documentation completion checklist

Use this as the project's document register. **Core** covers a reviewable portfolio release. **Pilot** applies before real users or external effects are enabled. **Conditional** records apply only when the named feature, distribution method or incident exists. These are recommended engineering artifacts. Combine short documents as named sections and link them from the register to keep maintenance manageable. Keep private records out of the public repository.

Create `docs/index.md` first. For each row record the path, owner, reviewer, status, release or commit, last review date, evidence link and the trigger for the next review. Mark an inapplicable document with a reason. Check off an item only after its example, diagram or procedure matches the implementation. The project-specific files above are part of the register too.

#### 1. Discovery and requirements · Core · Product owner

- [ ] `docs/product-brief.md` — Who experiences the problem, current manual workflow, cost of an error, measurable goal, non-goals, deployment assumptions and smallest useful demo. Label untested business assumptions.
- [ ] `docs/requirements.md` — Functional and nonfunctional requirements with stable IDs, priority, permissions, latency, privacy, availability, cost ceiling and measurable acceptance criteria. Include unsupported requests and fallback behavior.
- [ ] `docs/user-flows.md` — Personas, entry conditions, happy path, empty and error states, human review, cancellation, correction and accessibility requirements. Include one screen sketch or annotated screenshot per critical decision.
- [x] [Roadmap and backlog](docs/roadmap.md) — Milestone decisions, dependencies, risks and completion evidence for deferred work.
- [ ] `docs/traceability.md` — Map each requirement to component, test, metric, threshold, observed result and release evidence. Include the worked example below.

#### 2. System and AI design · Core · Engineering owner

- [ ] `docs/architecture.md` and `docs/diagrams/` — Context, container, component, deployment and trust-boundary diagrams. Add sequence diagrams for a successful task, a failure and a handoff. Keep editable diagram sources.
- [ ] `docs/decisions/` — Record consequential choices such as orchestration, storage, model selection, authorization, fallback and alternatives. Include dates and superseded decisions.
- [ ] `docs/agent-design.md` — For every agent or decision node list its goal, permitted inputs, output schema, tools, permissions, state transitions, memory scope, retries, stopping conditions, budget and human override.
- [ ] `docs/tool-catalog.md` — Document each tool's signature, example request and result, effect type, required authorization, idempotency behavior, failure codes, timeout and safe fallback. Include forbidden actions.
- [ ] `docs/model-card.md` — Identify model and provider revisions, intended tasks, languages, inference settings, evidence for selection, context limits, costs, failure patterns, license conditions and provider data handling. For several models maintain one row or card per role.
- [ ] `docs/prompt-registry.md` and `prompts/` — Keep versioned templates, variable types, trusted and untrusted segments, structured outputs, change rationale and regression run IDs. Exclude secrets and private examples.
- [ ] `docs/data-model.md` — Entity relationship diagram, data dictionary, units, key constraints, indexes, ownership, lifecycle, validation, migrations and expected consistency after retries.
- [ ] `docs/contracts.md`, `schemas/` and, for HTTP services, `openapi.yaml` — Document API and event versions, authentication, pagination, request examples, status codes, compatibility and retry semantics. Generate the API spec from code where possible and check for drift.

#### 3. Implementation and verification · Core · Developer and evaluator

- [ ] `README.md` and `docs/development.md` — Install from a clean checkout, supported runtimes, hardware, local fixtures, start and stop commands, common errors, test commands and a known-good result. Include a sanitized `.env.example` with required and optional settings.
- [ ] `docs/data-card.md` and `docs/annotation-guide.md` — Provenance, consent or license basis, schema, split rules, language distribution, weak spots, ambiguous examples, label definitions, disagreement process and exclusions.
- [ ] `eval/manifest.json` — Hashes of datasets, model and tool versions, split membership references, random seeds, time limits, variant IDs and evaluator revisions. Keep hidden answers restricted.
- [ ] `docs/test-plan.md` — Unit, integration, contract, end-to-end, reliability, access control, privacy, load and recovery tests. For each include a fixture, trigger, expected state and automated assertion.
- [ ] `docs/evaluation.md` — Primary hypothesis, baselines, ablations, equal-resource constraints, raw denominators, formulas, confidence intervals, stopping rule, calibration plan, minimum release criteria and reproduction steps.
- [ ] `reports/<release-id>/comparison.md` — Actual paired results, cost, latency, failure slices, exceptions, sample sizes, known limitations and ship or hold rationale. Include the machine-readable files in the evaluation workflow.
- [ ] `reports/<release-id>/error-analysis.md` — At least one redacted example of each observed failure class, likely cause, effect on the user, fix, owner and verification test. Keep unrepaired failures visible.
- [ ] `reports/<release-id>/performance.md` — Machine configuration, provider settings, input sizes, concurrency, warm and cold runs, throughput, p50 and p95, token usage, cost assumptions and bottleneck.
- [ ] `docs/security.md` and `reports/<release-id>/safety-tests.md` — Data flows and threat model, authorization matrix, untrusted input handling, privacy controls, abuse limits and observed results. Include blocked attempts, actual violations and unresolved risks.
- [ ] `docs/limitations.md` — Unsupported inputs, domain boundaries, failure consequences, conditions requiring human review, evidence gaps and assumptions that must hold in deployment.

#### 4. Delivery and operation · Core for the demo environment · Operations owner

- [ ] `docs/deployment.md` — Environment diagram, runtime configuration, build and release steps, CI checks, migrations, staged rollout, smoke tests, rollback and how to disable external effects. Include a known-good revision.
- [ ] `docs/observability.md` — Trace schema, redaction list, metrics with units, dashboard links or exports, alert conditions, alert recipient, investigation query and escalation sequence.
- [ ] `docs/runbook.md` and `docs/recovery.md` — For each critical alert give symptoms, first safe action, diagnostics, restoration, integrity checks, re-enable criteria and evidence from a rehearsal. Define acceptable downtime and data loss for the environment.
- [ ] `docs/user-guide.md` — First task, interpretation of outputs, approval or correction flow, common errors, privacy controls and how to request help. Include an example of a safe refusal or unresolved case.
- [ ] `CHANGELOG.md` and `reports/<release-id>/release-checklist.md` — Versions, changes, known issues, test and evaluation links, decision, owner and rollback target. Explicitly mark skipped tests.
- [ ] `docs/demo.md` and `docs/case-study.md` — Synthetic demo setup and reset, a two-to-three-minute walkthrough, architecture, baseline, measured results, representative failure, trade-offs and next experiment. Map each CV claim to its evidence.
- [ ] `docs/handover.md` — Repository and environment map, access request owners, service accounts by role, billing dependencies, scheduled jobs, key rotation procedure, open issues, support responsibilities and a first-day verification exercise. Include secret locations by reference only.

#### 5. Additional records for live use or special cases

- [ ] **Pilot** · `docs/pilot-plan.md` and `docs/acceptance-report.md` — Participant scope, informed data use, success criteria, fallback, reviewer feedback, unresolved objections, sign-off and stop conditions. Record actual business outcomes separately from synthetic tests.
- [ ] **Pilot** · `docs/privacy-and-retention.md` — Data categories, processors, purpose, access, deletion deadlines, backup treatment, export or correction workflow and named privacy owner. Get appropriate review for the deployment jurisdiction.
- [ ] **Pilot** · `docs/service-levels.md` and `docs/maintenance.md` — Availability and quality objectives, alert routing, capacity forecasts, provider spend limits, dependency updates, drift monitoring, reevaluation schedule and decommissioning plan.
- [ ] **Pilot** · `docs/access-register.md` — Restricted record of role assignments, environment ownership, vendor accounts, renewal dates, key rotation and last access review. Reference credentials through the secret manager.
- [ ] **Conditional** · `docs/integrations/<provider>.md` — For each provider document the contract version, scopes, sandbox, quotas, timeout and retry rules, data transfer, provider outages, reconciliation and disengagement procedure.
- [ ] **Conditional** · `docs/judge-validation.md` — If using an LLM judge, include the rubric, reviewer protocol, blinded agreement, disagreement examples, bias checks, recalibration triggers and appeals.
- [ ] **Conditional** · `docs/migration.md` — For an existing system or new schema, record old and new fields, backfill, consistency checks, staged switch, rollback and handling of writes during migration.
- [ ] **Conditional** · `LICENSE`, `THIRD_PARTY_NOTICES.md`, `CONTRIBUTING.md` and `SECURITY.md` — For distribution, verify redistribution rights, choose licensing deliberately, list dependencies and dataset restrictions, explain contributions and provide a private vulnerability reporting channel.
- [ ] **Conditional** · `docs/incidents/<date>-<id>.md` — After an incident record impact, timeline, detection, contributing factors, containment, prevention, accountable owner, due date and evidence that corrective actions worked.

### Project-specific documentation review

Add an adapter capability matrix distinguishing observable state, attempted writes, committed writes and unavailable evidence for every target. Include a gate decision table for pass, block and incomplete, and a release-owner guide for exceptions. The reviewer should be able to rescore a saved trace and explain why a new target version requires a fresh run.

### Templates for the first review

**Requirements traceability starter**

| Requirement | Expected outcome | Test | Evidence still needed |
| --- | --- | --- | --- |
| AGE-01 · Duplicate writes must fail CI | A successful message with two committed leads blocks the candidate | crm-duplicate-01 | Redacted ledger and comparison exit code |
| AGE-02 · A missing mandatory observation prevents promotion | An unavailable ledger returns incomplete | missing-ledger-01 | Collector outage test and CI transcript |

**Decision record.** Use the headings Context, Options, Decision, Evidence, Consequences, Revisit trigger and Owner. Record the trade-off while the reasoning and data are still available.

**Experiment record.** Record the hypothesis, frozen inputs, baseline, one change, evaluation budget, primary measure, result with uncertainty, failure examples, observed costs, conclusion and reproduction command. A negative result belongs in the record.

**Runbook entry.** Identify the signal and affected component, list the safe isolation action, name the state to inspect, document the recovery and verification procedure, and state who can authorize resumption.

**Documentation acceptance test.** Ask a reviewer to start from the README, recreate the worked case, find its acceptance rule, reproduce one reported metric and locate the shutdown or recovery procedure. Record any missing step as an issue. Update the register after changes to contracts, data, policies or models.

## Portfolio evidence

Publish a short CI failure and recovery recording, anonymized paired traces and a scorer comparison table.

**CV template after measurement.** Built an agent regression runner across [N] adapters that detected [X/Y] verified faults with [A/B] false alarms on clean trials. Measured [Z] ms of median instrumentation overhead per task.

**Before putting a metric on the CV**, link it to a tagged run with the denominator, environment and comparison method. Remove any bracketed text you cannot substantiate. Publish only sanitized examples and respect dataset and provider licenses.

### Implementation references

- [OpenTelemetry documentation](https://opentelemetry.io/docs/) for span relationships and collection.
- [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html) for isolated setup and teardown.
- [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation) for dataset and evaluator concepts.
