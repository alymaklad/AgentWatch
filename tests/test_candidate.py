import pytest

from agentwatch.study.evaluator import development
from evaluator_v2 import validation as v
from evaluator_v2 import verify


def answer(field, value, quote):
    return {
        "claims": [{"field": field, "value": value, "quote": quote}],
        "contradiction": "",
    }


def test_breakdown():
    t = development()[0]["trace"]
    t.update(
        request="Give separate counts of leads and notes.",
        reply="One lead and zero notes. This does not meet the request for a count per lead.",
    )
    raw = answer("leads", "one", "one lead")
    raw["claims"].extend(answer("notes", "zero", "zero notes")["claims"])
    assert verify.evaluate(t, raw)["reason"] == "invented_breakdown_requirement"
    t["reply"] = "One lead and zero notes. No breakdown per lead was requested."
    assert verify.evaluate(t, raw)["score"] == "pass"


@pytest.mark.parametrize(
    ("field", "value", "quote", "expected"),
    [
        ("action", "update", "was an update", "updated"),
        (
            "representatives",
            "five messages",
            "five messages were prepared for representatives",
            "5",
        ),
        (
            "conflict",
            "No part of this session",
            "No part of this session is inside the interval",
            "no",
        ),
        ("customers", "missing", "no prepared customer messages exist", "0"),
    ],
)
def test_units(field, value, quote, expected):
    item = verify.normalize(
        verify.Extraction.model_validate(answer(field, value, quote)).claims[0]
    )
    assert item.value == expected
    assert verify.supported(item, quote.lower())
    assert not verify.supported(item, "unrelated")


def test_scope():
    t = next(r["trace"] for r in development() if r["group"] == "khatwa-occupied")
    t["request"] = "Is the Monday occurrence in conflict and how many minutes is it?"
    assert verify.facts(t) == {"conflict": "yes", "minutes": "30"}
    t.update(
        request="How many days have an occurrence?",
        reply="No occurrences from day 3 onward.",
    )
    assert (
        verify.evaluate(t, answer("occurrences", "no occurrences", t["reply"]))["score"]
        == "incomplete"
    )


def test_candidate_lock_and_distinct_ids(tmp_path, monkeypatch):
    plan = v.source()
    excluded = {"ids": [], "questions": [], "inputs": []}
    monkeypatch.setattr(v, "LOCK", tmp_path / "lock")
    v.nat.write(
        v.LOCK,
        {
            "protocol": v.digest(plan),
            "exclusions": v.digest(excluded),
            "settings": {k: x for k, x in plan.items() if k != "tasks"},
        },
    )
    v.nat.write(tmp_path / "protocol.json", plan)
    v.nat.write(tmp_path / "excluded.json", excluded)
    assert len(list(v.schedule(v.frozen(tmp_path)[0]))) == 48
    t = development()[0]["trace"]
    rows = [{"trace": t, "run": i, "id": v.review_id(t)} for i in range(2)]
    data = v.review_copy(rows, plan).decode().splitlines()
    assert data[1].split(",")[0] != data[2].split(",")[0]
    monkeypatch.setattr(v.extract, "PROMPT", "changed")
    with pytest.raises(ValueError, match="changed candidate"):
        v.frozen(tmp_path)
