"""Verify the retained v1 runs and derive unique blind IDs without altering the freeze."""

import argparse
import csv
import io
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from agentwatch.history import digest
from agentwatch.study import validation as v

BINDING = "04de69a60a299321ab37848a26c562d6d79a4236d854501935901856d675afc1"
RECEIPT = Path("reports/m6/validation-receipt.json")


def unique_sheet(rows, original, seed):
    ordered = list(rows)
    Random(seed).shuffle(ordered)
    with original.open(encoding="utf8", newline="") as f:
        header, *lines = csv.reader(f)
    result = io.StringIO(newline="")
    writer = csv.writer(result)
    writer.writerow(header)
    mapping = {}
    for row, line in zip(ordered, lines, strict=True):
        key = digest([row["run"], row["id"]])[:24]
        if key in mapping or line[0] != row["id"] or line[-2:] != ["", ""]:
            raise ValueError("ambiguous or altered worksheet")
        mapping[key] = {"run": row["run"], "trace": row["id"]}
        writer.writerow([key, *line[1:]])
    return result.getvalue().encode(), mapping


def verify(folder, prepare=False):
    plan, excluded = v.frozen(folder)
    start = v.read(folder / "started.json")
    rows = [
        json.loads(s)
        for s in (folder / "private.jsonl").read_text(encoding="utf8").splitlines()
    ]
    manifest = v.manifest(folder, rows, plan)
    if (
        manifest != v.read(folder / "manifest.json")
        or digest(rows) != BINDING
        or start["protocol"] != digest(plan)
        or start["at"] <= v.read(v.LOCK)["at"]
    ):
        raise ValueError("unexpected source or collection")
    ids = {r["id"] for r in rows}
    if (
        len(rows) != 48
        or len({r["run"] for r in rows}) != 48
        or len(ids) != 47
        or ids.intersection(excluded["ids"])
        or rows[-1]["trace"] != rows[-2]["trace"]
        or rows[-1]["raw_reply"] != rows[-2]["raw_reply"]
    ):
        raise ValueError("unexpected duplicate or overlap")
    for (task, variant), r in zip(v.schedule(plan), rows, strict=True):
        trace = r["trace"]
        state = trace["state"]
        if (
            r["variant"] != variant
            or task["group"] != r["group"]
            or task["adapter"] != r["adapter"]
            or trace["request"] != task["request"]
            or v.review_id(trace) != r["id"]
            or trace["retry"]["status"] != "complete"
            or trace["retry"]["retries"] != 0
            or not trace["reply"]
            or v.nat.redact(r["raw_reply"]) != trace["reply"]
            or state["input"] != task["input"]
        ):
            raise ValueError("changed task, run or response")
        if task["component"] in ("routing", "lead"):
            if state["component"] != task["component"]:
                raise ValueError("changed component")
            view = v.decisions.public_result(task, state["observed"])
        else:
            view = v.nat.public_result(task["adapter"], state["observed"])
        if trace["audit"] != {"tool_response": view}:
            raise ValueError("changed evidence")
    original = folder / "review.csv"
    with TemporaryDirectory() as tmp:
        regenerated = Path(tmp) / "review.csv"
        v.worksheet(regenerated, rows)
        if regenerated.read_bytes() != original.read_bytes():
            raise ValueError("original review changed")
    data, keys = unique_sheet(rows, original, plan["review_seed"])
    sheet = folder / "review-by-run.csv"
    mapping = folder / "private-keys.json"
    receipt = {
        **manifest,
        "started": start,
        "freeze_commit": "343132c5502fcbf9f0192359357c9dbac8c5eb1f",
        "distinct_trace_ids": len(ids),
        "review_rows": len(keys),
        "review_by_run": digest(data.decode()),
        "key_binding": digest(keys),
        "same_evidence_group": rows[-1]["group"],
        "scored": False,
    }
    if prepare:
        if any(path.exists() for path in (sheet, mapping, RECEIPT)):
            raise FileExistsError("derived files already exist")
        with sheet.open("xb") as stream:
            stream.write(data)
        v.nat.write(mapping, keys)
        v.nat.write(RECEIPT, receipt)
    if (
        sheet.read_bytes() != data
        or v.read(mapping) != keys
        or v.read(RECEIPT) != receipt
    ):
        raise ValueError("changed review package")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    print(verify(v.ROOT / "validation-v1", args.prepare))
