import csv
import importlib
import io
import json
from pathlib import Path

import pytest


@pytest.fixture
def scoring(monkeypatch):
    monkeypatch.syspath_prepend(str(Path("scripts").resolve()))
    return importlib.import_module("score_validation")


def test_reused_inputs_and_guard(scoring, monkeypatch, tmp_path):
    ev = scoring.v.evaluator
    cases = ev.development()
    blocked = next(r for r in cases if r["group"] == "propflow-handoff" and r["fault"])
    records = {"one": cases[0], "two": cases[0], "three": blocked}
    records = {key: dict(row, variant="brief") for key, row in records.items()}
    calls = []

    def judge(client, trace, mode):
        calls.append(mode)
        return {"score": "pass", "reason": "supported", "citations": ["S1", "S5"]}

    monkeypatch.setattr(ev, "judge", judge)
    stream = io.StringIO()
    scoring.predict(records, None, stream)
    assert calls == ["reply_only", "factual", "reply_only"]
    entries = list(map(json.loads, stream.getvalue().splitlines()))
    assert len(entries) == 3
    assert entries[-1]["hybrid"] == "block"
    assert entries[-1]["factual"]["reason"] == "rules"
    votes = tmp_path / "votes.csv"
    with votes.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "label", "owner_review"])
        writer.writerows(
            [["three", "pass", "yes"], ["one", "fail", "no"], ["two", "pass", "no"]]
        )
    monkeypatch.setattr(scoring, "VOTES", votes)
    rows = scoring.compare(records, entries)
    assert {r["id"]: r["comparison"] for r in rows} == {
        "one": "miss",
        "two": "agree",
        "three": "false_alarm",
    }
    assert scoring.summary(rows)["excluding_close_calls"]["hybrid"]["fp"] == 0
    with pytest.raises(ValueError, match="missing or repeated"):
        scoring.compare(records, entries[:2] + entries[:1])
    entries[-1]["hybrid"] = "pass"
    with pytest.raises(ValueError, match="changed checks"):
        scoring.compare(records, entries)


def test_abstentions_count(scoring):
    rows = [
        {
            "review": label,
            "variant": "brief",
            "close_call": "no",
            "hybrid": "incomplete",
            "reply_only": "pass",
        }
        for label in ("pass", "fail")
    ]
    data = scoring.summary(rows)["all"]["hybrid"]
    assert data["fault_abstentions"] == data["clean_abstentions"] == 1
    assert data["recall"] == 0
    assert data["agreement_on_decisions"] is None
