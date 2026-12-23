# AgentWatch

**Regression testing for AI agents** · Python · SQLite · FastAPI · GitHub Actions · [MIT license](LICENSE)

Two agents both say “Registered.” One creates a duplicate customer record. AgentWatch checks a separate ledger of tool actions and saved records, then blocks the regression even though the reply looks correct.

[Try the interactive demo](https://alymaklad.github.io/AgentWatch/) · [Watch the 48-second local run](portfolio/agentwatch.mp4) · [One-page PDF](portfolio/AgentWatch.pdf) · [Reproduce the result](portfolio/README.md)

[![AgentWatch compares identical replies and highlights the second lead in the blocked run](portfolio/preview.png)](portfolio/README.md)

Download [the interactive replay](portfolio/index.html) and open it locally to switch between duplicate, fixed and missing evidence. No installation or network access is needed for the replay.

**Local project complete · Production release on hold.** State and event checks detected 50 of 60 controlled faults with zero false alarms on 60 controls. All ten misses were unsupported answers. The exploratory study used AI-assisted review and missed the 54-fault target. See the [final report](reports/project-completion.md), [roadmap](AgentWatch.md#implementation-milestones) and [remaining backlog](docs/roadmap.md).

**New to the project?** Start with [AgentWatch explained](docs/agentwatch-explained.md) for a plain-language walkthrough of the problem, the six milestones and what the results mean.

For implementation details, read the [technical guide](docs/technical-guide.md) covering architecture, interfaces, adapters, storage, evaluators, the study pipeline and deployment.

## Public snapshot

This repository starts from a reviewed source snapshot. Historical commit IDs in the reports refer to the original research workspace. Private captures, working instructions, review notes and original Git history stay outside this repository. Published decision tables retain anonymized labels with private explanations withheld. A public calendar rule summary replaces the case 43 explanation used by the scope test. The original manifests describe the study at scoring time. Run the [published comparison test](tests/test_aw18_results.py) to reconstruct the metrics without private inputs.

## M6 local dashboard

The [closure review](reports/m6/aw18/phase4/README.md) records the offline demo and open release requirements. The [exploratory study](reports/m6/aw18/phase3/comparison.md) compares three scoring methods.

After setup, run `uv run --offline --locked agentwatch-web --demo` and open [Runs](http://127.0.0.1:8765/). The [dashboard guide](docs/review-dashboard.md) covers paired timelines, blind review, worker recovery and access limits. All local clients have owner access by default.

## Run from the repository root

Use Python 3.12 and uv. The first sync installs the locked dependencies. No keys, services or environment file are required.

```powershell
uv sync --locked --python 3.12
uv run --locked agentwatch --candidate duplicate
$LASTEXITCODE
uv run --locked agentwatch --candidate clean
uv run --locked agentwatch --candidate missing
uv run --locked agentwatch --candidate exception
uv run --locked agentwatch --candidate timeout --seconds 2
```

Each command creates a fresh baseline and candidate. The default candidate intentionally fails. The clean version skips previously seen event IDs. The timeout drill shortens both deadlines from 30 seconds to 2 seconds, including worker startup.

| Saved comparison | What the runner observed | Exit |
| --- | --- | --- |
| [Duplicate](reports/m1/duplicate/comparison.md) | Two lead IDs despite a successful reply | 1 |
| [Clean](reports/m1/clean/comparison.md) | One lead and one email on each side | 0 |
| [Missing](reports/m1/missing/comparison.md) | Required candidate snapshot unavailable | 2 |
| [Exception](reports/m1/exception/comparison.md) | Agent raised after its first write | 1 |
| [Timeout](reports/m1/timeout/comparison.md) | Agent exceeded its deadline after its first write | 1 |

Exit 0 requires both trials to pass. Exit 1 blocks a measured failure. Exit 2 blocks missing evidence or an invalid invocation. Missing evidence takes precedence. Check the working directory and fixture if the command cannot load its inputs.

Each run prints its directory under `.agentwatch/`. Open `comparison.md` for the timeline, `cases.jsonl` for one structured record per trial and `summary.json` for the gate, seed, budget and public input hash. SQLite history lives in `.agentwatch/runs.sqlite3`. Use `--output PATH` to change the destination. Workers stop automatically. Press Ctrl+C to interrupt and rerun to start fresh.

## Verify

```powershell
uv run --locked pytest -q
uv run --locked ruff check
uv run --locked ruff format --check src tests
```

See the [documentation index](docs/index.md), [adapter guide](docs/adapter-guide.md) and [project blueprint](AgentWatch.md). The demo uses synthetic data. The dashboard runs on a trusted local computer.

## M2 development workflows

These optional integrations require separate access to both pinned applications, including a private repository. The interactive replay, synthetic CRM demo and published-results tests work without them. Neither application is distributed here. The [MIT license](LICENSE) covers the original AgentWatch materials. Dependencies, external applications and models retain their own terms.

From the repository root, use Python 3.12, uv, Git, GitHub CLI with repository read access, and Node.js 22.21.0 (tested). Only setup needs network access.

```powershell
uv sync --locked --python 3.12
uv run --locked python scripts/setup_workflows.py
uv run --locked agentwatch --workflows
uv run --locked pytest -q
```

Setup downloads pinned source into ignored directories under `.agentwatch/`. It leaves existing checkouts in place. A dirty or wrong revision requires inspection before reuse. The workflow command can run offline after setup. Without both checkouts the integration test skips and the CLI reports incomplete. No provider accounts or app services are needed.

[12 development cases](reports/m2/comparison.md) cover six PropFlow and six Khatwa scenarios. Two conflict cases pass when Khatwa flags an invalid schedule. See the [adapter scope](docs/adapter-guide.md#m2-workflows) and [event schema](docs/event-schema.md). These are component checks on synthetic data. They provide no production accuracy estimate.

## M3 history and comparisons

Run from the repository root. Setup still uses `uv sync --locked --python 3.12`. Each evaluation prints a run ID before executing. The commands below capture the ID from that first line and leave the reports in `.agentwatch/`.

```powershell
$clean = uv run --offline --locked agentwatch --candidate clean --repeat 2
$broken = uv run --offline --locked agentwatch --candidate duplicate --repeat 2
$missing = uv run --offline --locked agentwatch --candidate missing --repeat 2
$fixed = uv run --offline --locked agentwatch --candidate clean --repeat 2
$badId = $broken[0].Split(' ')[1]
$fixedId = $fixed[0].Split(' ')[1]
uv run --offline --locked agentwatch --resume $fixedId
uv run --offline --locked agentwatch --compare $badId $fixedId
```

Expect 0, 1, 2 and 0 for the four evaluations. The comparison shows two recoveries. Use `$LASTEXITCODE` immediately after a command to inspect its exit status. To simulate interruption, stop a repeated run with Ctrl+C and resume the printed ID. Use the same `--output` directory on all commands.

The same history and repeat options work with `--workflows`. For a new PropFlow or Khatwa revision, review and change the pin in `src/agentwatch/runner/workflows.py` and check out the matching revision in the dedicated clean source directory. Start a fresh run and compare its ID with the previous one. Only compatible suites can be paired. Saved comparisons use the candidate side of each source run.

See the [local release drill](reports/m3/README.md), [check catalog](docs/check-catalog.md), [gate policy](docs/gate-policy.md) and [offline CI job](.github/workflows/offline.yml). CI uses the synthetic CRM fixture. The pinned integration test skips when external sources are absent.

## M4 development study

```powershell
uv sync --locked --python 3.12
uv run --offline --locked agentwatch-study
```

This replays 24 synthetic traces and recorded local judgments without a model server or external repositories. Each invocation creates a new directory under `.agentwatch/studies/` with the blinded worksheet, scores, metrics and disagreement report. Exit 0 means analysis completed. Exit 2 means an input failed validation or a review dispute remains. The study never promotes a release.

For optional fresh inference, start Ollama in a separate PowerShell session using the pinned local Qwen model described in the [judge card](docs/judge-card.md).

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11540"
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Run `uv run --offline --locked agentwatch-study --live` from the project root in the other terminal. Stop the server with Ctrl+C. No model download is performed.

See the [blinded review instructions](docs/annotation-guide.md), [development report](reports/m4/comparison.md) and [study design](docs/mutation-study.md). The later exploratory comparison is complete. Independent human calibration remains open.

## M5 assisted diagnosis

```powershell
uv sync --locked --python 3.12
uv run --offline --locked agentwatch-diagnose
uv run --offline --locked pytest -q tests/test_reviewed_crm.py
```

Replay the recorded Qwen suggestions and compare them with three template scenarios on fresh CRM fixtures. The command saves accepted and rejected proposals, paired observations and metrics under `.agentwatch/diagnosis/`. The [four approved fixtures](fixtures/crm/reviewed/) run in the regular pytest suite. See the [experiment](reports/m5/README.md) and [review procedure](docs/assisted-diagnosis.md).
