"""Replay one reviewed failure cluster using two equal-budget development arms."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

import httpx

from agentwatch.contracts import Budget, Case, Expectations, PublicInput
from agentwatch.diagnosis.evidence import context, group_failures
from agentwatch.diagnosis.proposals import (
    OPTIONS,
    PROMPT,
    canonical,
    generate,
    schema,
    template,
    validate_batch,
)
from agentwatch.history import digest, source_hash
from agentwatch.runner.local import run
from agentwatch.study.judge import MODEL, REVISION

BUDGET = Budget(tool_calls=8, seconds=30)
TEMPLATES = ("AAA", "AAB", "AAAA")
CATALOG = Path("reports/m5")


def protocol(ctx):
    return digest([ctx, MODEL, REVISION, PROMPT, OPTIONS, schema()])


def expectation_key(ctx, proposal):
    return digest([ctx["family"], ctx["trace_hash"], proposal, BUDGET.model_dump()])


def as_case(proposal):
    return Case(
        case_id="crm-replay-" + proposal["pattern"].lower(),
        family="duplicate_delivery",
        fixture="crm_empty_v1",
        input=PublicInput(event_ids=tuple(proposal["pattern"]), intent="buy"),
        private_expectations=Expectations(
            logical_leads=proposal["leads"],
            max_notifications=proposal["max_notifications"],
        ),
        budget=BUDGET,
    )


def load_reviews():
    # Only the reviewed repository file supplies decisions. Model output never grants approval.
    registry = json.loads((CATALOG / "reviews.json").read_text(encoding="utf8"))
    ctx = context()
    approved = set()
    seen = set()
    for row in registry:
        proposal = row["proposal"]
        decision = validate_batch(ctx, [proposal])[0]
        if (
            "reject" in decision
            or row["key"] != expectation_key(ctx, proposal)
            or row["key"] in seen
        ):
            raise ValueError("invalid review entry")
        seen.add(row["key"])
        if row["decision"] == "approved" and row["reviewer"] == "project_owner":
            approved.add(row["key"])
    return approved


def exercise(ctx, proposal, approved):
    case = as_case(proposal)
    key = expectation_key(ctx, proposal)
    before, after = [run(case, variant, 17) for variant in ("duplicate", "clean")]
    faults = []
    if before.gate == "block" and after.gate == "pass":
        row = before.model_dump(mode="json")
        faults = sorted(group_failures([{**row, "attempt_id": case.case_id}]))
    return {
        "case_id": case.case_id,
        "key": key,
        "reviewed": key in approved,
        "reproduced": tuple(ctx["group"]) in faults,
        "faults": faults,
        "observations": [r.model_dump(mode="json") for r in (before, after)],
    }


def benchmark(ctx, arms, approved):
    rows = []
    metrics = {}
    proposals = {}
    for name, batch in arms.items():
        if len(batch) != 3:
            raise ValueError("expected three proposals")
        decisions = validate_batch(ctx, batch)
        unique = set()
        for decision in decisions:
            result = {"method": name, **decision}
            if "proposal" in decision:
                proposal = decision["proposal"]
                result.update(exercise(ctx, proposal, approved))
                unique.update(result["faults"])
                proposals.setdefault(canonical(proposal["pattern"]), result)
            rows.append(result)
        rejected = sum("reject" in d for d in decisions)
        hits = sum(len(r.get("faults", [])) for r in rows if r["method"] == name)
        metrics[name] = {
            "generated": len(batch),
            "rejected": rejected,
            "executed": len(batch) - rejected,
            "reproductions": hits,
            "unique_reproduced": len(unique),
            "redundant_reproductions": hits - len(unique),
            "additional_unique": len(unique - {tuple(ctx["group"])}),
            "unique_per_100": 100 * len(unique) / len(batch),
            "additional_per_100": 100
            * len(unique - {tuple(ctx["group"])})
            / len(batch),
        }
    return rows, metrics, list(proposals.values())


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8")


def export_reviewed(folder, ctx, rows, approved):
    """Export only verified expectations independently approved in the review ledger."""
    exported = set()
    for row in rows:
        if not row.get("reproduced"):
            continue
        proposal = row["proposal"]
        key = expectation_key(ctx, proposal)
        family = (ctx["family"], canonical(proposal["pattern"]))
        if key not in approved or family in exported:
            continue
        case = as_case(proposal)
        target = folder / "reviewed"
        target.mkdir(exist_ok=True)
        write_json(target / (case.case_id + ".json"), case.model_dump(mode="json"))
        exported.add(family)
    return len(exported)


def diagnose(folder, live=False):
    ctx = context()
    folder.mkdir(parents=True, exist_ok=False)
    if live:
        batch, usage = generate(ctx)
    else:
        recorded = json.loads((CATALOG / "generation.json").read_text(encoding="utf8"))
        if recorded["protocol"] != protocol(ctx):
            raise ValueError("stale recording")
        batch, usage = recorded["batch"], recorded["usage"]
    arms = {"model": batch, "template": [template(ctx, p) for p in TEMPLATES]}
    approved = load_reviews()
    rows, metrics, unique = benchmark(ctx, arms, approved)
    exported = export_reviewed(folder, ctx, rows, approved)
    summary = {
        "source": ctx,
        "protocol": protocol(ctx),
        "model": MODEL,
        "revision": REVISION,
        "mode": "live" if live else "replay",
        "recorded_usage": usage,
        "target_hash": source_hash(
            "adapters/fake.py", "runner/local.py", "evaluators/state.py"
        ),
        "budget_per_variant": BUDGET.model_dump(),
        "seed": 17,
        "metrics": metrics,
        "distinct_scenarios": len(unique),
        "approved": sum(r["reviewed"] for r in unique),
        "exported": exported,
        "human_review_minutes": None,
        "review_time_reason": "no timed review",
        "provider_spend_usd": 0,
        "local_compute_cost_usd": None,
    }
    write_json(folder / "summary.json", summary)
    (folder / "results.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf8"
    )
    lines = [
        "# Duplicate delivery investigation",
        "",
        "Suspected cause: repeated delivery creates a second lead.",
        "Evidence: "
        + ", ".join(e["id"] for e in ctx["commits"] if e["record"].startswith("lead-")),
        "",
        "| Method | Pattern | Buggy | Corrected | Review |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        if "reject" in r:
            lines.append(f"| {r['method']} | rejected | - | - | {r['reject']} |")
        else:
            old, new = r["observations"]
            review = "approved" if r["reviewed"] else "pending"
            lines.append(
                f"| {r['method']} | {r['proposal']['pattern']} | {old['gate']} | {new['gate']} | {review} |"
            )
    lines.extend(
        [
            "",
            "Each method has three slots with the same seed, tool limit and deadline.",
            "Only reviewed expectations can enter the development regression suite.",
        ]
    )
    for name, counts in metrics.items():
        lines.append(
            f"- {name} | Distinct fault groups reproduced: {counts['unique_reproduced']} of {counts['generated']} proposals. Additional groups: {counts['additional_unique']}."
        )
    lines.append(
        f"\nDistinct scenarios: {len(unique)}. Reviewed fixtures exported: {exported}."
    )
    text = "\n".join(lines) + "\n"
    (folder / "comparison.md").write_text(text, encoding="utf8")
    print(text, folder, sep="\n")
    return 0 if unique and all(r.get("reproduced", False) for r in rows) else 2


def main():
    parser = argparse.ArgumentParser(
        description="Investigate the saved development duplicate-delivery failure"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Generate suggestions with the local pinned Ollama model",
    )
    parser.add_argument("--output", type=Path, default=Path(".agentwatch/diagnosis"))
    args = parser.parse_args()
    try:
        return diagnose(args.output / uuid4().hex, args.live)
    except (ValueError, KeyError, TypeError, OSError, httpx.HTTPError) as exc:
        parser.exit(
            2,
            f"Diagnosis incomplete ({type(exc).__name__}). Check the development reports and local model.\n",
        )


if __name__ == "__main__":
    raise SystemExit(main())
