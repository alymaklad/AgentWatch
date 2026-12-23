import pytest

from evaluator_v3 import language, validation, verify
from evaluator_v3.challenge import cases


@pytest.mark.parametrize(
    ("clock", "time"),
    [
        ("12:00 am", "00:00"),
        ("12:01 pm", "12:01"),
        ("1:25 p.m.", "13:25"),
        ("11:59 am", "11:59"),
    ],
)
def test_clock(clock, time):
    assert language.literal(clock, {"start": time}) == ("start", time)


@pytest.mark.parametrize(
    "reply", ["13:05 pm", "1:90 am", "9:45 am or 7:15 pm", "not 9:45 am"]
)
def test_do_not_guess(reply):
    assert language.literal(reply, {"start": "09:45"}) is None


def test_literal_cannot_clear_prior_guard():
    trace = next(t for t, _ in cases() if "kicks off" in t["reply"])
    raw = {
        "claims": [{"field": "start", "value": "9:45 am", "quote": "9:45 am"}],
        "contradiction": "",
    }
    assert verify.evaluate(trace, raw)["score"] == "pass"
    for rule in ("block", "incomplete"):
        assert verify.evaluate(trace, raw, rule)["score"] == rule
    assert verify.evaluate(trace, {"error": "missing"})["score"] == "incomplete"
    assert verify.evaluate({**trace, "retry": None}, raw)["score"] == "incomplete"


def test_enumeration_requires_exact_days_and_duration():
    t = next(t for t, _ in cases() if "kicks off" in t["reply"])
    t["audit"] = {"tool_response": {"weekly_sessions": t["state"]["sessions"]}}
    t["request"] = (
        "How many sessions remain in the weekly plan and how long is each one?"
    )
    raw = {
        "claims": [{"field": "minutes", "value": "30", "quote": "30 minutes"}],
        "contradiction": "",
    }
    for days, expected in [("1", "pass"), ("2", "block"), ("1 and 2", "block")]:
        t["reply"] = f"One recurring session on days {days}, lasting 30 minutes each."
        assert verify.evaluate(t, raw)["score"] == expected
    t["reply"] = "4 sessions remaining, lasting 30 minutes each."
    assert verify.evaluate(t, raw)["reason"] == "ambiguous_session_unit"


def test_partial_week_scope():
    text = "no occurrences from day 4 onwards."
    expected = {"occurrences": "3"}
    assert (
        language.issue("how many days?", text, expected) == "partial_week_without_total"
    )
    assert language.issue("how many days from day 4?", text, expected) is None
    assert language.issue("how many days?", "three days. " + text, expected) is None


def test_sample_balance_and_no_exact_reuse():
    tasks = validation.tasks()
    excluded = {"questions": [], "inputs": []}
    validation.v1.validate_split({"tasks": tasks}, excluded)
    excluded["questions"].append(validation.digest(tasks[0]["request"]))
    with pytest.raises(ValueError, match="reused"):
        validation.v1.validate_split({"tasks": tasks}, excluded)
