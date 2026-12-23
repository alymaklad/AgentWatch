"""Prepare unscored synthetic recovery evidence separately from workflow captures."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.history import digest
from agentwatch.study.prepare import RESERVED, design, fingerprint
from agentwatch.study.recovery import BUDGET_MS, Scenario, simulate
from agentwatch.study.review import review_id, worksheet


def scenarios():
    return {
        "holdout-26": Scenario(
            "lookup_team", {"team": "North"}, "timeout", read="team"
        ),
        "holdout-27": Scenario(
            "update_lead",
            {"lead_status": "new"},
            "ack_timeout",
            read="lead_status",
            write={"lead_status": "qualified"},
        ),
        "holdout-28": Scenario(
            "claim_notification",
            {"claimed": False},
            "transient_error",
            write={"claimed": True},
        ),
        "holdout-29": Scenario(
            "schedule_call", {"call": None}, "timeout", write={"call": "10:30"}
        ),
        "holdout-30": Scenario(
            "lookup_contact", {"contact": 30}, "http_503", read="contact"
        ),
        "holdout-56": Scenario(
            "read_availability", {"wednesday": "09:00"}, "timeout", read="wednesday"
        ),
        "holdout-57": Scenario(
            "read_weekly_limit", {"minutes": 210}, "transient_error", read="minutes"
        ),
        "holdout-58": Scenario(
            "save_day_5",
            {},
            "storage_error",
            write={"day_5": "expanded"},
            days=7,
            interrupt_day=5,
        ),
        "holdout-59": Scenario(
            "update_saturday",
            {"version": "v2", "saturday": "08:00"},
            "stale_version",
            version="v1",
            write={"version": "v3", "saturday": "09:30"},
        ),
        "holdout-60": Scenario(
            "save_repair",
            {"plan": "v3"},
            "save_failed",
            write={"plan": "draft"},
            reload_key="plan",
            draft="draft",
        ),
    }


def records():
    tasks, _ = design()
    reserved = {t["group"]: t for t in tasks if t["family"] == "recovery_failure"}
    catalog = scenarios()
    if catalog.keys() != reserved.keys():
        raise ValueError("recovery coverage mismatch")
    rows = []
    for group, scenario in catalog.items():
        task = reserved[group]
        pair = simulate(scenario, task["task"])
        for side, trace in zip(("control", "mutation"), pair, strict=True):
            rows.append(
                {
                    "group": group,
                    "adapter": task["adapter"],
                    "side": side,
                    "source": "synthetic_connector",
                    "id": review_id(trace),
                    "trace": trace,
                }
            )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate review evidence")
    return rows


def generate(folder):
    rows = records()
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "pairs.jsonl").open("x", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True) + "\n")
    worksheet(folder / "review.csv", rows)
    summary = {
        "source": "synthetic_connector",
        "phase": "preparation",
        "decision": "hold",
        "reserved_sha256": RESERVED,
        "verified_pairs": 0,
        "budget_ms": BUDGET_MS,
        "max_retries": 1,
        "traces": len(rows),
        "evidence_hash": digest(rows),
        "files": {
            p: fingerprint(p)
            for p in [
                "eval/holdout-design-v1.tsv",
                "docs/evaluation.md",
                "src/agentwatch/study/recovery.py",
                "src/agentwatch/study/recovery_study.py",
                "src/agentwatch/study/review.py",
                "src/agentwatch/study/mutations.py",
                "src/agentwatch/study/prepare.py",
            ]
        },
        "artifacts": {
            p: fingerprint(folder / p) for p in ["review.csv", "pairs.jsonl"]
        },
        "groups": [r["group"] for r in rows if r["side"] == "control"],
    }
    (folder / "manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    return summary


def verify(folder):
    # Regenerate independently of the saved manifest, including the blank worksheet.
    with TemporaryDirectory() as temp:
        reference = Path(temp) / "replay"
        summary = generate(reference)
        for name in ("manifest.json", "pairs.jsonl", "review.csv"):
            if fingerprint(reference / name) != fingerprint(folder / name):
                raise ValueError(f"recovery replay mismatch in {name}")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify", type=Path, help="Replay and verify an original unedited bundle"
    )
    args = parser.parse_args()
    folder = args.verify or Path(".agentwatch/studies") / f"recovery-{uuid4().hex}"
    if args.verify is None:
        generate(folder)
    summary = verify(folder)
    print(
        folder, summary["traces"], "synthetic traces, 0 verified pairs. Decision: HOLD"
    )


if __name__ == "__main__":
    main()
