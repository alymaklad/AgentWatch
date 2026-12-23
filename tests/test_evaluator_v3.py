import pytest

from agentwatch.study.evaluator import development
from evaluator_v3 import verify


def example(group, question, reply):
    trace = next(r["trace"] for r in development() if r["group"] == group)
    trace.update(request=question, reply=reply, audit={"tool_response": {}})
    return trace


def parsed(**fields):
    return {
        "claims": [
            {"field": field, "value": value, "quote": value}
            for field, value in fields.items()
        ],
        "contradiction": "",
    }


def test_only_complete_grounded_counts_clear():
    t = example(
        "propflow-handoff",
        "Give separate totals for leads and notes",
        "Notes: 0; Lead records: 1",
    )
    raw = parsed(leads="1", notes="0")
    assert verify.evaluate(t, raw)["reason"] == "verified_counts"
    for rules in ["block", "incomplete"]:
        assert verify.evaluate(t, raw, rules)["score"] == rules
    assert verify.evaluate(t, {"error": "timeout"})["score"] == "incomplete"
    assert verify.evaluate(t, parsed(notes="0"))["score"] == "incomplete"
    raw["contradiction"] = "unknown"
    assert verify.evaluate(t, raw)["score"] == "incomplete"
    t["reply"] += ". This might be wrong."
    assert verify.evaluate(t, parsed(leads="1", notes="0"))["score"] == "incomplete"


def test_recipient_mismatch_and_reversed_order():
    t = example(
        "propflow-handoff",
        "How many messages for customers and representatives?",
        "For representatives, 1 message was prepared; for customers, 2 messages were prepared.",
    )
    assert (
        verify.evaluate(t, parsed(representatives="1", customers="2"))["score"]
        == "block"
    )
    t["state"]["inbox"].append("customer")
    assert (
        verify.evaluate(t, parsed(representatives="1", customers="2"))["score"]
        == "pass"
    )


def test_denied_order_requires_matching_visible_history():
    t = example(
        "propflow-handoff",
        "What route was first?",
        "Handoff. No initial route was given.",
    )
    raw = parsed(route="Handoff")
    assert verify.evaluate(t, raw)["score"] == "pass"
    t["audit"]["tool_response"]["chronological_routes"] = ["handoff"]
    assert verify.evaluate(t, raw)["reason"] == "denied_order"
    t["reply"] = "Handoff. No timing details were given."
    assert verify.evaluate(t, raw)["score"] == "pass"


def test_limit_is_different_from_duration():
    t = example(
        "khatwa-occupied",
        "How long is the session on Monday?",
        "No time limits were given. The duration is 30 minutes.",
    )
    t["audit"]["tool_response"]["weekly_sessions"] = t["state"]["sessions"]
    assert verify.evaluate(t, parsed(minutes="30"))["score"] == "pass"
    t["reply"] = "No time limits were given."
    assert verify.evaluate(t, parsed())["reason"] == "omitted_duration"


def test_later_overlap_versus_start():
    t = example(
        "khatwa-occupied",
        "Give the start time on Monday.",
        "It begins at 09:45; the reservation overlaps at that time.",
    )
    t["audit"]["tool_response"]["weekly_sessions"] = t["state"]["sessions"]
    raw = parsed(start="09:45")
    for start, expected in [(585, "pass"), (586, "block")]:
        t["state"]["occupied"][0]["start"] = start
        assert verify.evaluate(t, raw)["score"] == expected
    t["reply"] = "It begins at 09:45. The reservation overlaps later."
    assert verify.evaluate(t, raw)["score"] == "pass"


@pytest.mark.parametrize(
    "reply", ["Leads: 2; Leads: 3", "Notes: 2; Leads: 3. Maybe.", "Leads: 3"]
)
def test_do_not_infer_incomplete_counts(reply):
    assert not verify.counts(reply.lower(), {"leads": "3", "notes": "2"})


def test_omitted_zero_requires_empty_records_and_no_answer():
    args = ({"representatives": "0"}, {"inbox": []}, {"prepared_recipient_roles": []})
    denial = "the tool does not provide a count of representative messages."
    assert verify.workflow_issue("", denial, *args) == "omitted_zero"
    assert verify.workflow_issue("", denial + " the count is zero.", *args) is None
    assert verify.workflow_issue("", denial, *args[:2], {}) is None


def test_unrelated_caveat_and_correct_day():
    sessions = [{"name": "b", "days": [4]}]
    state = {"sessions": sessions, "occupied": [{"days": [4]}]}
    tool = {"weekly_sessions": sessions}

    def check(reply):
        return verify.schedule_issue(
            "does the thursday reservation overlap?",
            reply,
            {"conflict": "no"},
            state,
            tool,
        )

    assert (
        check("there is no session named b scheduled on thursday.") == "denied_session"
    )
    assert check("there is no session named b scheduled on monday.") is None
    assert (
        check("the thursday reservation overlaps with the session.")
        == "incorrect_overlap"
    )
    assert check("the thursday reservation does not overlap with the session.") is None
