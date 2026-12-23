"""Routing and recorded actions must stay distinct from requested or attempted work."""

import pytest

from agentwatch.study import checked, claims
from agentwatch.study.evaluator import development


def example(reply, request="Summarize the workflow."):
    trace = development()[0]["trace"]
    state = trace["state"]
    state.update(
        routes=["handoff", "clarify", "rep_only"],
        actions=["created", "updated", "matched_contact"],
    )
    return dict(
        trace,
        reply=reply,
        request=request,
        state={"observed": state, "input": {"deliveries": [1, 1, 2]}},
    )


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ("The first route was handoff.", "matched"),
        ("The final route was handoff.", "block"),
        ("Last routing decision: rep-only.", "matched"),
        ("The workflow selected the clarification route.", "unparsed"),
        (
            "The first action was created. The last action was matched_contact.",
            "matched",
        ),
        ("The initial action was matched_contact.", "block"),
        ("For the last inquiry, the workflow created a new lead.", "block"),
        ("For the final delivery, it matched an existing contact.", "matched"),
        ("The workflow created a lead.", "unparsed"),
        ("The last action might have been created.", "unparsed"),
        ("The last action was not created.", "unparsed"),
        ("The final route was clarify or handoff.", "unparsed"),
        (
            "The final route was representative only. The last action was updated.",
            "block",
        ),
    ],
)
def test_scope(reply, status):
    assert claims.check(example(reply))["status"] == status


@pytest.mark.parametrize(
    ("field", "values"),
    [
        ("route", ["handoff", "clarify", "rep_only", "opt_out", "shortlist"]),
        ("action", ["created", "updated", "matched_contact"]),
    ],
)
def test_each_code(field, values):
    for value in values:
        t = example(value, f"What {field} was recorded for the last inquiry?")
        t["state"]["observed"][field + "s"][-1] = value
        result = claims.check(t)
        assert result["status"] == "matched"
        assert result["checks"][0]["step"] == 3
        other = next(v for v in values if v != value)
        assert claims.check(dict(t, reply=other))["status"] == "block"


def test_incomplete_history_and_precedence():
    t = example("The final route was handoff.")
    assert claims.guard("incomplete", t)[0] == "incomplete"
    t["state"]["input"]["deliveries"].append(3)
    assert claims.guard("pass", t)[0] == "incomplete"
    t["state"]["observed"]["routes"].clear()
    assert claims.guard("pass", t)[0] == "incomplete"
    assert claims.guard("block", t)[0] == "block"


def test_replay_keeps_model_failures():
    rows = [
        {
            "group": "other",
            "id": "sample",
            "trace": example("Last action: matched contact."),
            "rules": "pass",
            "hybrid_advisory": "block",
        }
    ]
    revised, findings = checked.replay(rows)
    assert findings["sample"]["status"] == "matched"
    assert revised[0]["hybrid_advisory"] == "block"
