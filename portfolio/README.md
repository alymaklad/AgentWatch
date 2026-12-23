# AgentWatch · AI engineering case study

[Try the interactive replay](https://alymaklad.github.io/AgentWatch/) · [Watch the 48-second local demo](agentwatch.mp4) · [Read the one-page PDF](AgentWatch.pdf) · [Offline HTML](index.html)

Download the HTML file and open it in a browser if the repository viewer shows source. It works offline. The recording shows selected output from the local CI command on commit `3cf91c7`. It omits run IDs and paths. The interactive page replays the matching synthetic development examples. Neither requires credentials or a live model.

![Both agents reply Registered. The candidate commits an extra lead and is blocked.](preview.png)

## A three-minute technical walkthrough

**1. Find the regression.** Open **Duplicate** and inspect the recorded events. The same fictional inquiry arrives twice. Both agents say “Registered.” The [rule](../docs/check-catalog.md) allows one lead per distinct inquiry. The candidate commits a second lead at event 7. The runner reads a separate ledger, so a successful reply cannot erase that write.

**2. Verify the fix.** Choose **Fixed**. The [corrected target](../src/agentwatch/adapters/fake.py) remembers event IDs and skips one it already processed. Each side saves one lead and sends one email inside the test fixture. In **Missing data**, the log still records activity. A missing independent snapshot leaves the outcome unverified. This stops the check even though the agent reports success.

**3. Inspect the trade-off.** On 60 controlled pairs, stored records exposed 47 faults. Event history raised this to 50 with zero false alarms on 60 controls. The target was 54. All ten misses involved false claims about otherwise correct records. The reply judge saw no answer on 80 traces and declined another six. The [comparison](../reports/m6/aw18/phase3/comparison.md) measures coverage on an AI-assisted reference. Production release remains on hold.

## Reproduce the gate locally

From the repository root, install Python 3.12 and uv. The first sync may download locked dependencies. After that, these examples work offline. No application checkout, model server or API key is required. Run each line separately in PowerShell. The first and last candidates intentionally exit with nonzero codes.

```powershell
uv sync --locked --python 3.12
$broken = uv run --offline --locked agentwatch --candidate duplicate --repeat 2 --output .agentwatch/portfolio
$LASTEXITCODE
$broken
$fixed = uv run --offline --locked agentwatch --candidate clean --repeat 2 --output .agentwatch/portfolio
$LASTEXITCODE
$fixed
$badId = $broken[0].Split(' ')[1]
$fixedId = $fixed[0].Split(' ')[1]
uv run --offline --locked agentwatch --compare $badId $fixedId --output .agentwatch/portfolio
uv run --offline --locked agentwatch --candidate missing --repeat 2 --output .agentwatch/portfolio
$LASTEXITCODE
```

| Check | Expected result | Saved evidence |
| --- | --- | --- |
| Duplicate | Exit 1, two regressions | [Duplicate writes](../reports/m3/duplicate/comparison.md) |
| Fixed | Exit 0, two stable passes | [Corrected writes](../reports/m3/fixed/comparison.md) |
| Compare saved candidates | Exit 0, two recoveries | [Recovered trials](../reports/m3/recovery/comparison.md) |
| Missing snapshot | Exit 2, incomplete | [Missing evidence](../reports/m3/missing/comparison.md) |

The repeats test consistency. They count as one scenario in this demonstration. The remote CI service was not exercised.

## Verify one metric and recover a run

Run the following from the same directory. The first test rebuilds the published statistics using trace IDs and reference labels. The portfolio tests check the replay and score table against those records.

```powershell
uv run --offline --locked pytest -q tests/test_aw18_results.py tests/test_portfolio.py
$m = (Get-Content -Raw reports/m6/aw18/phase3/metrics.json | ConvertFrom-Json).overall.rules
100 * $m.tp / ($m.tp + $m.fn + $m.fault_abstentions)
uv run --offline --locked agentwatch --resume $fixedId --output .agentwatch/portfolio
```

The calculation gives 83.3% after rounding. Its denominator includes undecided faults. Resuming preserves compatible completed trials. To recover from interruption, use the interrupted ID with the same output directory and unchanged inputs. Press Ctrl+C to stop the CLI or optional dashboard. See the [recovery policy](../docs/gate-policy.md#resume-and-recovery) and [dashboard boundaries](../docs/review-dashboard.md).

## What to inspect in the code

- [Runner](../src/agentwatch/runner/local.py) isolates attempts and records actions independently of the agent.
- [Offline workflow](../.github/workflows/offline.yml) runs checks and preserves evidence on failure.
- [Phase 3 runner](../scripts/aw18_phase3.py) verifies frozen inputs, records one attempt and reconstructs the comparison without new inference.
- [Failure analysis](../reports/m6/aw18/phase3/failures.md) covers the three gains from event history and all ten incorrect claims.
