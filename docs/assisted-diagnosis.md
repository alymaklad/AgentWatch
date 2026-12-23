# Assisted diagnosis for duplicate deliveries

The development command investigates one saved [M3 failure](../reports/m3/duplicate/comparison.md). It groups failed checks by rule, tool and failure class. Two candidate repeats share the key `lead_count / lead / lead_count_mismatch`. Their shared symptom is a second committed lead. A plausible cause is that the agent processes the same inquiry twice. The fake target's duplicate variant intentionally does this.

## Evidence boundary

The catalog accepts only duplicate, fixed and missing CRM examples with repeats 1 or 2. Each source is capped at 64 KiB and each trace at 20 events. The model receives a fixed projection with event and synthetic record IDs, the grouping key, a source hash, the original delivery pattern and counts from at most three related M2 development cases. It cannot supply paths, run code, query the holdout or modify a target. These are bounded retrieval functions called by the runner. The model does not browse the repository.

The [proposal validator](../src/agentwatch/diagnosis/proposals.py) only accepts synthetic letters, bounded counts, a supported cause and both lead commit IDs in order. It drops unsafe fields and invalid references and records rejection codes. Renaming A and B does not change the delivery pattern. The runner rejects repeats within a method, then deduplicates across methods for review. Common proposals run in both arms to preserve equal execution budgets.

## Reproduce

Run from the repository root after syncing the locked environment.

```powershell
uv run --offline --locked agentwatch-diagnose
```

The command reuses the recorded suggestions and executes fresh trusted fake agents. The output is under `.agentwatch/diagnosis/<id>/`. A zero exit means all six development slots reproduced the source defect and passed on the clean variant. Exit 2 indicates rejected or inconclusive work, failed reproduction, or invalid inputs. This command does not authorize promotion. To generate fresh suggestions, use the same loopback server and model as the [M4 instructions](../README.md#m4-development-study) and add `--live`. New outputs go to a separate directory.

## Review boundary

The [review list](../reports/m5/reviews.json) contains one entry per distinct pattern. A reviewer checks the two cited commits, replay order, expected leads and notification cap. The project owner records an explicit decision in the trusted repository. Only an approved decision by project_owner with the exact expectation key enables export. The key covers the trace, source family, proposal and budget. Changes need a fresh review. Preserve earlier decisions in Git. This is a local repository convention, not authenticated multi-user authorization.

After approval, rerun the command. Only reproduced and approved scenarios appear in the output's `reviewed/` directory. Each exported JSON file is a regular CRM fixture. Use `agentwatch --case <path> --candidate duplicate` to reproduce exit 1 and `agentwatch --case <path> --candidate clean` for exit 0. No generated fixture enters the frozen study automatically.

## Limits

The tested targets are the repository's buggy and corrected fake CRM variants. This is a controlled experiment on a single seeded fault, not a comparison of deployed versions or a search across all adapters. The fixture records a first-seen inquiry number on each committed effect. Checks require exactly one lead and at most one notification per distinct inquiry, even when totals look correct. They do not verify real recipient identity or delivery.
