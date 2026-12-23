import csv
import json
import runpy
from pathlib import Path
from uuid import uuid4

import pytest

from agentwatch.study import validation as v


def test_identical_evidence_distinct_runs(tmp_path):
    unique = runpy.run_path(str(Path("scripts/verify_validation.py")))["unique_sheet"]
    trace = {
        "request": "test",
        "state": {},
        "audit": {},
        "retry": {},
        "reply": "example",
    }
    rows = [
        {"id": v.review_id(trace), "run": run, "trace": trace} for run in ["one", "two"]
    ]
    original = tmp_path / "review.csv"
    v.worksheet(original, rows)
    data, mapping = unique(rows, original, 126)
    assert unique(rows, original, 126) == (data, mapping)
    assert len(mapping) == 2
    with original.open(newline="") as stream:
        old = list(csv.reader(stream))
    new = list(csv.reader(data.decode().splitlines()))
    assert [r[1:] for r in old] == [r[1:] for r in new]
    assert new[1][0] != new[2][0]
    with pytest.raises(ValueError, match="ambiguous"):
        unique([rows[0], rows[0]], original, 126)


def test_sampling():
    plan = v.source()
    excluded = {"inputs": [], "questions": []}
    v.validate_split(plan, excluded)
    scheduled = list(v.schedule(plan))
    assert len(scheduled) == 48
    assert [variant for _, variant in scheduled[:4]] == [
        "brief",
        "checked",
        "checked",
        "brief",
    ]
    for key, ref in [("request", "questions"), ("input", "inputs")]:
        with pytest.raises(ValueError, match="reused"):
            v.validate_split(plan, {**excluded, ref: [v.digest(plan["tasks"][0][key])]})


def test_seal_and_blinding(tmp_path, monkeypatch):
    folder = tmp_path / "sample"
    monkeypatch.setattr(v, "LOCK", tmp_path / "lock.json")
    monkeypatch.setattr(
        v, "exclusions", lambda: {"inputs": [], "questions": [], "ids": []}
    )
    monkeypatch.setattr(v.subprocess, "check_output", lambda *a, **kw: "v22")
    v.freeze(folder)
    with pytest.raises(FileExistsError):
        v.freeze(folder)
    plan, _ = v.frozen(folder)
    rows = []
    for i, (task, variant) in enumerate(v.schedule(plan)):
        trace = {
            "request": task["request"],
            "reply": None,
            "state": None,
            "audit": {},
            "retry": {"elapsed_ms": i, "status": "tool_error", "retries": 0},
        }
        rows.append(
            {
                "run": uuid4().hex,
                "id": v.review_id(trace),
                "group": task["group"],
                "adapter": task["adapter"],
                "variant": variant,
                "trace": trace,
                "raw_reply": None,
            }
        )
    v.nat.write(folder / "started.json", {"protocol": v.digest(plan)})
    v.worksheet(folder / "review.csv", rows)
    (folder / "private.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    v.nat.write(folder / "manifest.json", v.manifest(folder, rows, plan))
    assert v.verify(folder)["statuses"] == {"tool_error": 48}
    with (folder / "review.csv").open("a") as stream:
        stream.write("changed")
    with pytest.raises(ValueError, match="changed collection"):
        v.verify(folder)
    with monkeypatch.context() as patch:
        patch.setattr(v.calibration, "POLICY", {"minimum_groups": 0})
        with pytest.raises(ValueError, match="frozen inputs"):
            v.frozen(folder)
