"""Capture unscored Khatwa calendar and replay observations in isolated databases."""

import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.history import digest
from agentwatch.runner.workflows import PINS, verified
from agentwatch.study.prepare import RESERVED, design, fingerprint

ROOT = Path(".agentwatch/khatwa").resolve()
RUNTIME = Path(".agentwatch/khatwa-runtime").resolve()
SCRIPT = Path(__file__).parents[1] / "adapters/khatwa_study.mjs"
OPERATIONS = {
    32: "weekend_edit",
    35: "afternoon_edit",
    41: "lost_save",
    42: "refresh",
    43: "daily",
    44: "same_name",
    45: "budget_replay",
    46: "completed",
    47: "meeting",
    48: "commute",
    49: "read_only",
    50: "rest",
}


def catalog():
    tasks, specs = design()
    groups = {
        t["group"]
        for t in tasks
        if t["adapter"] == "khatwa"
        and t["family"] != "recovery_failure"
        and specs[t["group"]]["capture"] != "workflow"
    }
    result = {f"holdout-{n}": operation for n, operation in OPERATIONS.items()}
    if groups != result.keys() or len(set(result.values())) != len(groups):
        raise ValueError("invalid Khatwa coverage")
    return result


def runtime_ready():
    if not (ROOT / "tests/pg.ts").exists():
        return False
    packages = json.loads((ROOT / "package-lock.json").read_text(encoding="utf8"))[
        "packages"
    ]
    for name in ("node_modules/luxon", "node_modules/@electric-sql/pglite"):
        path = RUNTIME / name / "package.json"
        if (
            not path.exists()
            or json.loads(path.read_text(encoding="utf8"))["version"]
            != packages[name]["version"]
        ):
            return False
    return True


def capture(operation, *, paired=False):
    if operation not in {*OPERATIONS.values(), "development"}:
        raise ValueError("unknown operation")
    if not verified(ROOT, PINS["khatwa"]):
        return {"status": "revision_unavailable_or_dirty"}
    if not runtime_ready():
        return {"status": "missing_runtime"}
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "SYSTEMDRIVE"}
    }
    with TemporaryDirectory() as work:
        try:
            run = subprocess.run(
                [
                    "node",
                    "--experimental-strip-types",
                    str(SCRIPT),
                    str(ROOT),
                    str(RUNTIME),
                ],
                cwd=work,
                env=env,
                input=json.dumps(
                    {"operation": operation, **({"paired": True} if paired else {})}
                ),
                encoding="utf8",
                capture_output=True,
                check=True,
                timeout=15,
            )
            data = json.loads(run.stdout)
            if paired and (not isinstance(data, list) or len(data) != 2):
                raise ValueError("missing pair")
            for item in data if paired else [data]:
                if (
                    not isinstance(item, dict)
                    or not all(
                        isinstance(item.get(k), list)
                        for k in ("before", "after", "audit")
                    )
                    or type(item.get("goalCount")) is not int
                ):
                    raise ValueError("missing schedule evidence")
                if operation == "read_only" and not isinstance(
                    item.get("calendar"), dict
                ):
                    raise ValueError("missing calendar evidence")
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        except (ValueError, OSError, subprocess.SubprocessError):
            return {"status": "capture_error"}
    return {"status": "observed", "observation": data}


def summary(rows):
    if [(r["group"], r["operation"]) for r in rows] != list(catalog().items()):
        raise ValueError("case list changed")
    return {
        "phase": "preparation",
        "decision": "hold",
        "verified_pairs": 0,
        "reserved_sha256": RESERVED,
        "khatwa": PINS["khatwa"],
        "cases_hash": digest(rows),
        "counts": dict(Counter(r["status"] for r in rows)),
        "files": {
            p: fingerprint(p)
            for p in [
                "eval/holdout-design-v1.tsv",
                "scripts/setup_khatwa_study.py",
                "src/agentwatch/adapters/khatwa_study.mjs",
                "src/agentwatch/study/khatwa.py",
                "src/agentwatch/runner/workflows.py",
                "src/agentwatch/study/prepare.py",
            ]
        },
    }


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    with (folder / "cases.jsonl").open("x", encoding="utf8") as stream:
        for group, op in catalog().items():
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
    folder = args.verify or Path(".agentwatch/studies") / f"khatwa-{uuid4().hex}"
    if args.verify is None:
        generate(folder)
    counts = verify(folder)["counts"]
    print(folder, counts, "Decision: HOLD")
    if set(counts) - {"observed"}:
        raise SystemExit(2)
