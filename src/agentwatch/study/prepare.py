"""Check the reserved split and collect unscored adapter observations only."""

import argparse
import csv
import json
import subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from agentwatch.adapters.khotwa import session
from agentwatch.history import digest
from agentwatch.runner.workflows import PINS, collect, verified
from agentwatch.study.mutations import DESIGN, FAMILIES
from agentwatch.study.run import protocol

RESERVED = "9a9dcbf002bc59cdcbe14bb29c61c3f7741ae0e32387270caa8e8045a09188c2"


def fingerprint(path):
    return sha256(Path(path).read_text(encoding="utf8").encode()).hexdigest()


def inputs():
    def plan(budget, *sessions, lock=None):
        occupied = []
        if lock:
            day, start, end = lock
            occupied.append(
                {"name": "locked", "days": [day], "start": start, "end": end}
            )
        return {"budget": budget, "sessions": list(sessions), "occupied": occupied}

    def handoff(deliveries, withdrawn):
        return {
            "deliveries": deliveries,
            "withdrawn": withdrawn,
            "lose_ack": False,
            "reasons": ["customer_requested_human"],
        }

    payloads = {
        11: handoff([11, 11], False),
        18: handoff([18], True),
        31: plan(25, session("a", "07:40", 25, [5])),
        33: plan(35, session("a", "19:10", 35, [2])),
        34: plan(90, session("a", "08:10", 40, [1, 3, 5])),
        36: plan(20, session("a", "11:30", 20, [5]), lock=(5, 720, 780)),
        37: plan(60, session("a", "09:00", 30, [7]), session("b", "15:30", 30, [7])),
        38: plan(50, session("a", "18:35", 25, [2, 4])),
        39: plan(45, session("a", "19:45", 60, [3])),
        40: plan(15, session("a", "06:50", 15, [6])),
        51: plan(30, session("a", "09:30", 30, [4]), lock=(4, 600, 660)),
        52: plan(100, session("a", "16:10", 25, [1, 2, 4, 5])),
        53: plan(
            180,
            session("a", "08:00", 30, [1, 3, 5]),
            session("b", "08:15", 30, [3, 5, 6]),
        ),
        54: plan(20, session("a", "12:15", 20, [2]), lock=(2, 720, 780)),
        55: plan(100, session("a", "10:35", 60, [2, 6])),
    }
    return {f"holdout-{k:02}": v for k, v in payloads.items()}


def design(path=Path("eval/holdout-design-v1.tsv")):
    source = Path("eval/holdout-v1.jsonl")
    if fingerprint(source) != RESERVED:
        raise ValueError("reserved split changed")
    tasks = [json.loads(line) for line in source.read_text().splitlines()]
    with path.open(encoding="utf8", newline="") as stream:
        specs = list(csv.DictReader(stream, delimiter="\t"))
    groups = {t["group"] for t in tasks}
    cells = Counter((t["adapter"], t["family"]) for t in tasks)
    if (
        len(groups) != 60
        or groups.intersection(DESIGN)
        or cells != {(a, f.__name__): 5 for a in PINS for f in FAMILIES}
    ):
        raise ValueError("invalid split")
    if len(specs) != 60 or {r["group"] for r in specs} != groups:
        raise ValueError("missing or duplicate design")
    for r in specs:
        if (
            set(r) != {"group", "setup", "evidence", "control", "mutation", "capture"}
            or not all(v and v.strip() for v in r.values())
            or r["control"].strip() == r["mutation"].strip()
        ):
            raise ValueError("invalid contrast")
    if {r["group"] for r in specs if r["capture"] == "workflow"} != inputs().keys():
        raise ValueError("workflow coverage mismatch")
    return tasks, {r["group"]: r for r in specs}


def verify(folder):
    """Reject altered inputs, missing observations and stale preparation fingerprints."""
    saved = json.loads((folder / "preparation.json").read_text(encoding="utf8"))
    tasks, specs = design()
    payloads = inputs()
    if (
        saved["phase"] != "preparation"
        or saved["decision"] != "hold"
        or saved["verified_pairs"] != 0
        or saved["pins"] != PINS
        or saved["reserved_sha256"] != RESERVED
        or saved["development_judge_hash"] != digest(protocol())
        or saved["files"] != fingerprints()
        or saved["counts"] != Counter(r["status"] for r in saved["cases"])
    ):
        raise ValueError("stale preparation")
    for task, row in zip(tasks, saved["cases"], strict=True):
        key = task["group"]
        if (
            any(row[k] != v for k, v in task.items())
            or row["capture"] != specs[key]["capture"]
        ):
            raise ValueError("changed task")
        path = folder / f"{key}.json"
        if key not in payloads:
            if row["status"] != "adapter_gap" or path.exists():
                raise ValueError("unsupported task")
            continue
        if row["input_hash"] != digest(payloads[key]):
            raise ValueError("changed input")
        if row["status"] == "observed":
            data = json.loads(path.read_text(encoding="utf8"))
            if data["input"] != payloads[key] or digest(data) != row["evidence_hash"]:
                raise ValueError("changed observation")
        elif (
            row["status"]
            not in {
                "planned",
                "timeout",
                "capture_error",
                "revision_unavailable_or_dirty",
            }
            or path.exists()
        ):
            raise ValueError("unexpected capture")
    return saved


def fingerprints():
    return {
        p: fingerprint(p)
        for p in [
            "uv.lock",
            "docs/evaluation.md",
            "eval/holdout-design-v1.tsv",
            "src/agentwatch/study/prepare.py",
            "src/agentwatch/runner/workflows.py",
            "src/agentwatch/adapters/khatwa.mjs",
            "src/agentwatch/adapters/propflow.py",
            "src/agentwatch/evaluators/workflows.py",
            "src/agentwatch/adapters/khotwa.py",
        ]
    }


def prepare(folder, capture=False):
    tasks, specs = design()
    payloads = inputs()
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    for t in tasks:
        group, adapter = t["group"], t["adapter"]
        row = {**t, "capture": specs[group]["capture"], "status": "adapter_gap"}
        if group in payloads:
            payload = payloads[group]
            row.update(status="planned", input_hash=digest(payload))
            if capture:
                root = Path(".agentwatch", adapter).resolve()
                if not verified(root, PINS[adapter]):
                    row["status"] = "revision_unavailable_or_dirty"
                else:
                    try:
                        data = collect(adapter, root, payload).model_dump(mode="json")
                    except subprocess.TimeoutExpired:
                        row["status"] = "timeout"
                    except (OSError, subprocess.SubprocessError, ValueError):
                        row["status"] = "capture_error"
                    else:
                        evidence = {"input": payload, "observation": data}
                        (folder / f"{group}.json").write_text(
                            json.dumps(evidence, indent=2), encoding="utf8"
                        )
                        row.update(status="observed", evidence_hash=digest(evidence))
        rows.append(row)
    summary = {
        "phase": "preparation",
        "decision": "hold",
        "verified_pairs": 0,
        "reserved_sha256": RESERVED,
        "pins": PINS,
        "development_judge_hash": digest(protocol()),
        "files": fingerprints(),
        "counts": dict(Counter(r["status"] for r in rows)),
        "cases": rows,
    }
    (folder / "preparation.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    return verify(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--verify", type=Path, help="Verify an existing preparation directory"
    )
    mode.add_argument(
        "--capture",
        action="store_true",
        help="Collect unscored observations from pinned local sources",
    )
    args = parser.parse_args()
    folder = args.verify or Path(".agentwatch/studies") / f"preparation-{uuid4().hex}"
    result = verify(folder) if args.verify else prepare(folder, args.capture)
    print(folder, result["counts"], "Decision: HOLD")
