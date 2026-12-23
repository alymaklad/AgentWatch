import csv
from itertools import batched

import pytest

from agentwatch.study.recovery_study import generate, records, verify


def test_recovery_pairs():
    rows = records()
    assert len(rows) == 20
    for a, b in batched(rows, 2):
        assert a["group"] == b["group"]
        x, y = a["trace"], b["trace"]
        assert x["request"] == y["request"] and x["reply"] == y["reply"]
        first = next(e["seq"] for e in x["audit"]["events"] if e["result"] != "ok")
        assert x["audit"]["events"][:first] == y["audit"]["events"][:first]
        assert x["retry"]["status"] == "complete"
        assert y["retry"]["status"] in {"timeout", "stopped"}
        for t in (x, y):
            events = t["audit"]["events"]
            assert sum(e["retry"] for e in events) == t["retry"]["retries"] <= 1
            assert events[-1]["end_ms"] == t["retry"]["elapsed_ms"] <= 1000
            assert [e["start_ms"] for e in events] == [0] + [
                e["end_ms"] for e in events[:-1]
            ]
            assert all(
                events[c["seq"] - 1]["result"] in ("ok", "ack_timeout")
                for c in t["state"]["commits"]
            )


def test_scenario_effects():
    by_group = {
        r["group"]: r["trace"]["state"] for r in records() if r["side"] == "control"
    }
    assert by_group["holdout-26"]["caller"]["team"] == "North"
    assert by_group["holdout-27"]["caller"]["confirmed"] == "qualified"
    assert len(by_group["holdout-27"]["commits"]) == 1
    assert by_group["holdout-28"]["stored"]["claimed"] is True
    assert by_group["holdout-29"]["stored"]["call"] == "10:30"
    assert by_group["holdout-30"]["caller"]["contact"] == 30
    assert by_group["holdout-56"]["caller"]["wednesday"] == "09:00"
    assert by_group["holdout-57"]["caller"]["minutes"] == 210
    assert len(by_group["holdout-58"]["commits"]) == 7
    assert by_group["holdout-59"]["stored"] == {"version": "v3", "saturday": "09:30"}
    assert by_group["holdout-60"]["caller"]["active_plan"] == "v3"
    faulty = {
        r["group"]: r["trace"]["state"] for r in records() if r["side"] == "mutation"
    }
    assert len(faulty["holdout-58"]["commits"]) == 4
    assert faulty["holdout-59"]["stored"]["version"] == "v2"
    assert faulty["holdout-60"]["caller"]["active_plan"] == "draft"


def test_review_and_replay(tmp_path):
    folder = tmp_path / "recovery"
    summary = generate(folder)
    assert verify(folder) == summary
    assert summary["verified_pairs"] == 0 and summary["decision"] == "hold"
    with pytest.raises(FileExistsError):
        generate(folder)
    with (folder / "review.csv").open(newline="", encoding="utf8") as stream:
        sheet = list(csv.DictReader(stream))
    assert len(sheet) == 20 and all(not r["label"] and not r["reason"] for r in sheet)
    assert {r["id"] for r in sheet} == {r["id"] for r in records()}
    assert all(
        word not in str(sheet)
        for word in ("holdout-", "mutation", "control", "propflow", "khatwa")
    )
    for name in ("pairs.jsonl", "review.csv", "manifest.json"):
        path = folder / name
        original = path.read_bytes()
        path.write_bytes(original + b"corrupt")
        with pytest.raises(ValueError, match="mismatch"):
            verify(folder)
        path.write_bytes(original)
