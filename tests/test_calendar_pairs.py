import csv
from copy import deepcopy

import pytest

from agentwatch.study import calendar_pairs as pairs
from agentwatch.study.review import review_id, worksheet


def example():
    row = {"habit_id": 1, "scheduled_time": "11:00"}
    return {
        "before": [row],
        "after": [row],
        "habitsBefore": [{"id": 1}],
        "habitsAfter": [{"id": 1}],
        "calendar": {"attempts": [], "created": 0, "links": 0},
        "audit": [{"role": "reader"}],
    }


def test_approved_permission_failure_does_not_need_a_commit(monkeypatch):
    monkeypatch.setattr(pairs.khatwa, "catalog", lambda: {"holdout-49": "read_only"})
    clean = example()
    denied = deepcopy(clean)
    denied["calendar"]["attempts"] = ["insert"]
    source = [
        {
            "group": "holdout-49",
            "operation": "read_only",
            "status": "observed",
            "observation": [denied, clean],
        }
    ]
    records = pairs.records(source)
    assert [r["fault"] for r in records] == [True, False]
    assert records[0]["id"] != records[1]["id"]
    denied["calendar"]["attempts"] = []
    with pytest.raises(ValueError, match="contrast"):
        pairs.records(source)
    denied["before"] = []
    with pytest.raises(ValueError, match="starting states"):
        pairs.records(source)


def test_capture_rejects_incomplete_batch():
    with pytest.raises(ValueError, match="missing"):
        pairs.records([])


def test_meeting_change_must_preserve_other_task():
    clean = example()
    clean["before"] = [{"habit_id": 1, "scheduled_time": "10:00", "target_minutes": 60}]
    clean["after"] = deepcopy(clean["before"]) + [
        {"habit_id": 2, "scheduled_time": "09:00"}
    ]
    clean["habitsAfter"].append({"id": 2})
    clean["remaining"] = 0
    faulty = deepcopy(clean)
    faulty["after"][0]["target_minutes"] = 45
    pairs.check_contrast("holdout-47", clean, faulty)
    faulty["after"][1]["scheduled_time"] = "08:30"
    with pytest.raises(ValueError, match="contrast"):
        pairs.check_contrast("holdout-47", clean, faulty)


def test_blind_review_validation(tmp_path, monkeypatch):
    folder = tmp_path / "review"
    folder.mkdir()
    trace = {
        "request": "Check schedule",
        "audit": {},
        "state": {"events": 1},
        "retry": {},
        "reply": None,
    }
    key = review_id(trace)
    record = {"group": "private", "fault": False, "id": key, "trace": trace}
    monkeypatch.setattr(pairs, "verify", lambda folder: None)
    import json

    (folder / "pairs.jsonl").write_text(json.dumps(record))
    original = folder / "review.csv"
    worksheet(original, [record])
    assert "private" not in original.read_text()

    def vote(name, label, reason="S2 shows one event", change=False):
        with original.open(newline="") as stream:
            rows = list(csv.reader(stream))
        rows[1][-2:] = [label, reason]
        if change:
            rows[1][2] = "{}"
        path = tmp_path / name
        with path.open("w", newline="") as out:
            csv.writer(out).writerows(rows)
        return path

    a = vote("a", "pass")
    assert pairs.review_status(tmp_path, [a])["private"][key] == "pending"
    b = vote("b", "fail")
    assert pairs.review_status(tmp_path, [a, b])["private"][key] == "disagreement"
    with pytest.raises(ValueError, match="duplicate"):
        pairs.review_status(tmp_path, [a, a])
    with pytest.raises(ValueError, match="reason"):
        pairs.review_status(tmp_path, [vote("c", "pass", "")])
    with pytest.raises(ValueError, match="changed"):
        pairs.review_status(tmp_path, [vote("d", "fail", change=True)])
