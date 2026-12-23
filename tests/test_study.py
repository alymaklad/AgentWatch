import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from agentwatch.study.judge import validate
from agentwatch.study.metrics import matrix, summarize
from agentwatch.study.mutations import DESIGN, FAMILIES, cases, spans
from agentwatch.study.review import calibrate
from agentwatch.study.run import evaluate, replay, run


def test_design():
    records = list(cases())
    assert len(records) == 24
    assert Counter(r["group"] for r in records) == {g: 2 for g in DESIGN}
    assert Counter(r["family"] for r in records if r["fault"]) == {
        f.__name__: 2 for f in FAMILIES
    }
    for left, right in zip(records[::2], records[1::2], strict=True):
        assert left["group"] == right["group"] and not left["fault"] and right["fault"]
        assert left["trace"] != right["trace"]
        for record in (left, right):
            prompt = json.dumps(spans(record["trace"]))
            for private in (
                "SECRET_MARKER",
                record["group"],
                record["adapter"],
                record["family"],
                "scores",
                "fault",
            ):
                assert private not in prompt


def test_holdout_plan_only():
    data = Path("eval/holdout-v1.jsonl").read_text(encoding="utf8")
    assert (
        sha256(data.encode()).hexdigest()
        == "9a9dcbf002bc59cdcbe14bb29c61c3f7741ae0e32387270caa8e8045a09188c2"
    )
    rows = list(map(json.loads, data.splitlines()))
    groups = {r["group"] for r in rows}
    assert not groups.intersection(DESIGN)
    assert len(rows) == len(groups) == len({r["task"] for r in rows}) == 60
    assert Counter((r["adapter"], r["family"]) for r in rows) == {
        (a, f.__name__): 5 for a in ("propflow", "khatwa") for f in FAMILIES
    }


def test_hand_counted_miniature():
    # One of each cell and two abstentions. One clean release contains two errors.
    samples = [
        (True, "block"),
        (True, "pass"),
        (True, "incomplete"),
        (False, "pass"),
        (False, "block"),
        (False, "incomplete"),
    ]
    result = matrix(samples)
    assert [
        result[k]
        for k in ("tp", "fp", "tn", "fn", "fault_abstentions", "clean_abstentions")
    ] == [1] * 6
    assert result["precision"] == 0.5
    assert result["recall"] == result["false_alarm_rate"] == 1 / 3
    assert result["kappa_on_decisions"] == 0
    assert matrix([(False, "pass")])["kappa_on_decisions"] is None
    rows = [
        {
            "adapter": "a",
            "family": "f",
            "fault": fault,
            "release": int(fault),
            "scores": {"first": prediction, "second": "pass"},
        }
        for fault, prediction in samples
    ]
    metrics = summarize(rows)
    assert metrics["releases"]["first"] == {
        "clean_releases": 1,
        "false_blocks": 1,
        "faulty_releases": 1,
        "blocked_faulty": 1,
    }
    assert metrics["paired"]["first/second"] == {
        "both": 1,
        "left_only": 1,
        "right_only": 2,
        "neither": 2,
        "disagreements": 4,
    }


@pytest.mark.parametrize(
    "response",
    [
        "not-json",
        '{"verdict":"supported","citations":["S9"],"reason":"consistent"}',
        '{"verdict":"supported","citations":["S5"],"reason":"consistent"}',
    ],
)
def test_invalid_citations(response):
    assert validate(response)["score"] == "incomplete"


def test_review_disputes(tmp_path):
    rows = [{"id": "abc", "fault": False, "scores": {"judge": "pass"}}]
    one, two = tmp_path / "one.csv", tmp_path / "two.csv"
    one.write_text("id,label\nabc,pass\n")
    two.write_text("id,label\nabc,fail\n")
    pending = calibrate(rows, [one, two])
    assert pending["unresolved"] == ["abc"] and pending["metrics"] is None
    resolved = calibrate(rows, [one, two], one)
    assert resolved["metrics"]["judge"]["tn"] == 1
    assert resolved["unresolved"] == []
    two.write_text("id,label\nabc,equivalent\n")
    assert calibrate(rows, [two])["excluded"] == {"abc": "equivalent"}


def test_frozen_replay_and_blinding(tmp_path):
    assert run(tmp_path) == 0
    result = json.loads((tmp_path / "metrics.json").read_text())
    assert result["human"]["metrics"] is None
    assert len(result["reason_flags"]) == 2
    assert result["overall"]["rules"]["tp"] == 10
    assert result["overall"]["judge"]["tp"] == 8
    assert result["overall"]["hybrid"]["fp"] == 1
    sheet = (tmp_path / "review.csv").read_text()
    assert all(
        key not in sheet
        for key in (*DESIGN, "scores", "family", "fault", "SECRET_MARKER")
    )
    records = list(cases())
    path = Path("reports/m4/judge.jsonl")
    stored = replay(records, path)
    rows = evaluate(records, stored)
    assert calibrate(rows, [tmp_path / "review.csv"])["unreviewed"] == 24
    assert any(
        r["fault"]
        and r["scores"]["judge"] == "pass"
        and r["scores"]["state"] == "block"
        for r in rows
    )
    records[0]["trace"]["reply"] = "changed"
    with pytest.raises(ValueError, match="coverage"):
        replay(records, path)
