"""Collect unscored PropFlow component evidence without modifying the reserved split."""

import argparse
import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.history import digest
from agentwatch.runner.workflows import PINS, verified
from agentwatch.study.prepare import RESERVED, design, fingerprint

ROOT = Path(".agentwatch/propflow").resolve()
PIN = PINS["propflow"]
OPERATIONS = {
    1: "route",
    2: "phone_match",
    3: "villa",
    4: "owner",
    5: "newest",
    6: "phone_create",
    7: "calendar",
    8: "stop",
    9: "note",
    10: "conflict",
    12: "archive",
    13: "concurrent",
    14: "lost_ack",
    15: "replay",
    16: "phone_optout",
    17: "case_optout",
    19: "limit",
    20: "queued",
    21: "roster",
    22: "budget",
    23: "no_owner",
    24: "partial",
    25: "internal",
}


def approved_design():
    tasks, specs = design()
    with Path("eval/propflow-approved-v2.tsv").open(
        encoding="utf8", newline=""
    ) as stream:
        updates = list(csv.DictReader(stream, delimiter="\t"))
    if sorted(r["group"] for r in updates) != [
        "holdout-02",
        "holdout-06",
        "holdout-07",
        "holdout-12",
    ]:
        raise ValueError("invalid PropFlow revision")
    for row in updates:
        original = specs[row["group"]]
        if (
            row.keys() != original.keys()
            or not all(row.values())
            or row["capture"] != original["capture"]
            or row["control"] == row["mutation"]
        ):
            raise ValueError("invalid approved contrast")
        specs[row["group"]] = row
    return tasks, specs


def catalog():
    tasks, specs = approved_design()
    groups = {
        t["group"]
        for t in tasks
        if t["adapter"] == "propflow"
        and t["family"] != "recovery_failure"
        and specs[t["group"]]["capture"] != "workflow"
    }
    result = {f"holdout-{n:02}": op for n, op in OPERATIONS.items()}
    if result.keys() != groups or len(set(result.values())) != len(groups):
        raise ValueError("invalid PropFlow coverage")
    return result


def capture(operation):
    if operation not in {*OPERATIONS.values(), "dev_create", "dev_match"}:
        raise ValueError("unknown operation")
    if not verified(ROOT, PIN):
        return {"status": "revision_unavailable_or_dirty"}
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "SYSTEMDRIVE"}
    }
    with TemporaryDirectory() as work:
        try:
            run = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-m",
                    "agentwatch.adapters.propflow_study",
                    str(ROOT),
                ],
                input=json.dumps({"operation": operation}),
                env=env,
                cwd=work,
                timeout=15,
                encoding="utf8",
                capture_output=True,
                check=True,
            )
            data = json.loads(run.stdout)
            if not isinstance(data, dict) or not data:
                raise ValueError("missing evidence")
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        except (ValueError, subprocess.SubprocessError, OSError):
            return {"status": "capture_error"}
    return {
        "status": "input_rejected" if "rejected" in data else "observed",
        "observation": data,
    }


def summary(rows):
    plan = catalog()
    if [(r["group"], r["operation"]) for r in rows] != list(plan.items()):
        raise ValueError("case list changed")
    return {
        "phase": "preparation",
        "decision": "hold",
        "verified_pairs": 0,
        "reserved_sha256": RESERVED,
        "propflow": PIN,
        "fixture_revision": "propflow-v2",
        "cases_hash": digest(rows),
        "counts": dict(Counter(row["status"] for row in rows)),
        "files": {
            path: fingerprint(path)
            for path in [
                "uv.lock",
                "eval/holdout-design-v1.tsv",
                "eval/propflow-approved-v2.tsv",
                "src/agentwatch/study/propflow.py",
                "src/agentwatch/adapters/propflow.py",
                "src/agentwatch/adapters/propflow_study.py",
                "src/agentwatch/runner/workflows.py",
                "src/agentwatch/study/prepare.py",
            ]
        },
    }


def generate(folder):
    plan = catalog()
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    with (folder / "cases.jsonl").open("x", encoding="utf8") as stream:
        for group, op in plan.items():
            row = {"group": group, "operation": op, **capture(op)}
            rows.append(row)
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()
    (folder / "manifest.json").write_text(
        json.dumps(summary(rows), indent=2) + "\n", encoding="utf8"
    )


def verify(folder):
    rows = [
        json.loads(line)
        for line in (folder / "cases.jsonl").read_text(encoding="utf8").splitlines()
    ]
    result = summary(rows)
    if result != json.loads((folder / "manifest.json").read_text(encoding="utf8")):
        raise ValueError("changed evidence or preparation inputs")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    folder = args.verify or Path(".agentwatch/studies") / f"propflow-{uuid4().hex}"
    if args.verify is None:
        generate(folder)
    counts = verify(folder)["counts"]
    print(folder, counts, "Decision: HOLD")
    if set(counts) - {"observed", "input_rejected"}:
        raise SystemExit(2)
