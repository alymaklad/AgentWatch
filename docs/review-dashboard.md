# Local review dashboard

From the repository root, run the following commands.

```powershell
uv sync --locked --python 3.12
uv run --offline --locked agentwatch-web --demo
```

Open [Runs](http://127.0.0.1:8765/). Use Ctrl+C to stop the server. The demo queues five synthetic CRM comparisons once per database. Omit `--demo` to keep the existing history without seeding. The [workflow setup](../README.md) is needed only for the pinned PropFlow and Khatwa cases.

## Walk through a comparison

1. Open **Consecutive retry**. Its A, A, B inputs represent two distinct inquiries. Both versions can give the same reply. Compare committed writes in the two timelines. Lead 2 repeats A, and lead 3 belongs to B.
2. Download the JSON report to inspect the underlying evidence. It excludes reviewer comments. A missing snapshot makes the comparison incomplete.
3. In the review queue, select a completed CRM run. Cite a numbered event, choose a verdict and explain the observed outcome. Keep personal data and secrets out of notes. Submissions append to the history and cannot change the automated decision. A local owner who has already seen the result cannot provide an independent blind label.
4. Use **New run** for another comparison. Each CRM version runs once with a five-second budget. The workflow suite has a separate results table. The dashboard stores its own history separately from CLI runs.

## Access

Use only on a trusted machine. The server binds to 127.0.0.1. By default every local client has owner permissions. Do not expose this server through a proxy, public tunnel or shared network.

For role testing, set `AGENTWATCH_ACCOUNTS` before startup to a JSON object keyed by login name. Each value contains `workspace` (1–48 letters, digits, underscores or hyphens), `role` and `password` (at least 12 characters). Use temporary credentials. The browser uses HTTP Basic authentication over loopback. Demo seeding is disabled in this mode. Use separate browser profiles for each role.

| Role | Workspace permissions |
| --- | --- |
| owner | Launch, cancel, inspect, export and review |
| operator | Launch, cancel, inspect and export |
| viewer | Inspect and export |
| reviewer | See completed CRM review tasks and submit verdicts without access to the automated result |

## Recovery and retention

One worker uses SQLite under `.agentwatch/web/`. Each launch has a workspace-specific request key to prevent duplicate jobs on repeated submission. A worker renews its 15-second claim during execution. Restart the server after an interruption. Once the claim expires the next attempt takes ownership. Cancellation prevents publication immediately, although the current bounded trial can finish.

The worker checks for expired records at startup and about once per minute between jobs. After 30 days from completion it clears report contents and reviews. Job and attempt metadata remain. This is logical deletion. Protect the database, backups and any downloaded files separately.

Run `uv run --offline --locked pytest -q tests/test_web.py` to check workspace and role boundaries, cancellation, retention, evidence integrity, redaction and recovery. The recovery test stops the worker at the first synthetic CRM write, moves the stored expiry into the past, retries, then submits a stale pass. The retry's block must survive.

## Release status

The dashboard exercises development fixtures. The [completed exploratory comparison](../reports/m6/aw18/phase3/comparison.md) uses separate evidence. The [closure review](../reports/m6/aw18/phase4/README.md) records the local recovery drill and release hold. Hosted operation and independent calibration remain unverified.
