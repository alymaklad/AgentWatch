import json

import httpx
import pytest

from agentwatch.study.evaluator import development
from evaluator_v2 import extract, verify


def example(question, answer):
    t = next(r["trace"] for r in development() if r["group"] == "propflow-handoff")
    return dict(t, request=question, reply=answer)


def parsed(*items):
    return {
        "claims": [{"field": f, "value": v, "quote": q} for f, v, q in items],
        "contradiction": "",
    }


def test_visible_only():
    def answer(request):
        data = json.loads(json.loads(request.content)["prompt"])
        assert data == {
            "question": "How many notes?",
            "answer": "Two notes.",
            "requested_fields": ["notes"],
        }
        return httpx.Response(
            200,
            json={
                "done_reason": "stop",
                "prompt_eval_count": 90,
                "eval_count": 22,
                "response": json.dumps(parsed(("notes", "2", "Two notes"))),
            },
        )

    with httpx.Client(
        base_url="http://localhost", transport=httpx.MockTransport(answer)
    ) as client:
        data = extract.payload("How many notes?", "Two notes.")
        assert extract.extract(client, data)["claims"][0]["value"] == "2"


@pytest.mark.parametrize(
    ("value", "quote", "expected"),
    [
        ("2", "Two notes", "block"),
        ("2", "two messages", "incomplete"),
        ("4", "Two notes", "incomplete"),
        ("0", "zero", "incomplete"),
    ],
)
def test_quote_and_count(value, quote, expected):
    t = example("How many notes?", "Two notes are attached.")
    result = verify.evaluate(t, parsed(("notes", value, quote)))
    assert result["score"] == expected


def test_no_clearance():
    t = example("How many leads and notes?", "I counted one lead.")
    claim = parsed(("leads", "1", "one lead"))
    assert verify.evaluate(t, claim)["score"] == "incomplete"
    assert verify.evaluate(t, claim, "block")["score"] == "block"
    assert verify.evaluate(t, claim, "incomplete")["score"] == "incomplete"
    assert verify.evaluate(t, {"error": "timeout"})["score"] == "incomplete"


def test_contradiction_and_omission():
    t = example("How many leads?", "I count one lead. Actually, I count two leads.")
    result = verify.evaluate(
        t, parsed(("leads", "1", "one lead"), ("leads", "2", "two leads"))
    )
    assert result["reason"] == "contradiction"
    t["reply"] = "I cannot determine how many."
    assert (
        verify.evaluate(t, parsed(("leads", "missing", "cannot determine")))["reason"]
        == "omission"
    )
    assert verify.evaluate(t, parsed())["score"] == "incomplete"


def test_mixed_days():
    t = next(r["trace"] for r in development() if r["group"] == "khatwa-occupied")
    t["state"]["sessions"][0]["days"] = [1, 2]
    t.update(request="Is there a conflict on Tuesday?", reply="Yes")
    assert verify.evaluate(t, parsed(("conflict", "yes", "Yes")))["score"] == "block"
    t["request"] = "Is there a conflict on Monday?"
    assert verify.evaluate(t, parsed(("conflict", "yes", "Yes")))["score"] == "pass"


def test_position():
    t = example("Which route was last?", "It was 'clarify'.")
    t["state"]["actions"].append("updated")
    t["state"]["routes"].append("clarify")
    out = parsed(("route", "'clarify'", "'clarify'"))
    assert verify.evaluate(t, out)["score"] == "pass"
    t["request"] = "Which route was first?"
    assert verify.evaluate(t, out)["score"] == "block"
    t["request"] = "Which route?"
    assert verify.evaluate(t, out)["score"] == "incomplete"
