import json

import httpx
import pytest

from agentwatch.study import checked, claims, decisions
from agentwatch.study.evaluator import development


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        ("I cannot determine the representative count.", "block"),
        (
            "There were a total of 2 messages for representatives and customers. The representative count is unknown.",
            "block",
        ),
        ("I don't know.", "block"),
        ("One representative message. The customer count is unknown.", "unparsed"),
        (
            "There was a total of 1 message for representatives. The destination is uncertain.",
            "unparsed",
        ),
        ("Representative messages prepared: 1.", "matched"),
        ("The role breakdown is complicated.", "unparsed"),
        (None, "incomplete"),
    ],
)
def test_omission(answer, status):
    t = next(r["trace"] for r in development() if r["group"] == "propflow-handoff")
    t.update(
        request="How many messages were prepared for representatives?", reply=answer
    )
    assert claims.check(t)["status"] == status
    del t["state"]["inbox"]
    assert claims.check(t)["status"] == "incomplete"


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        ("The reservation 'a' starts at 09:45.", "block"),
        ('Session "locked" overlaps the reservation.', "block"),
        ("Session 'a' overlaps reservation 'locked'.", "matched"),
        ("Is the reservation 'a' booked?", "unparsed"),
        ("The reservation 'a' might be cancelled.", "unparsed"),
        ("The reservation 'b' is booked.", "unparsed"),
    ],
)
def test_calendar_roles(answer, status):
    t = next(r["trace"] for r in development() if r["group"] == "khatwa-occupied")
    assert claims.check(dict(t, reply=answer))["status"] == status


def test_routing_only():
    t = {
        "state": {
            "component": "routing",
            "observed": {"routes": ["handoff", "opt_out"]},
            "input": {"deliveries": [{}, {}]},
        },
        "request": "What route was selected for the last inquiry?",
        "reply": "The route for the last inquiry was 'opt_out'.",
    }
    assert claims.check(t)["status"] == "matched"
    assert claims.check(dict(t, reply="Final route: handoff."))["status"] == "block"
    assert (
        claims.check(dict(t, reply="Final action: updated."))["status"] == "incomplete"
    )
    t["state"]["observed"]["routes"].pop()
    assert claims.check(t)["status"] == "incomplete"


def test_decision_collection(tmp_path, monkeypatch):
    folder = tmp_path / "decisions"
    decisions.freeze(folder)
    monkeypatch.setattr(decisions.workflows, "verified", lambda *_: True)
    monkeypatch.setattr(decisions.nat, "check_model", lambda *_: None)

    def observe(task, root):
        n = len(task["input"]["deliveries"])
        return {
            "routes": ["clarify"] * n,
            "actions": ["updated"] * n,
            "private": "hidden",
        }

    monkeypatch.setattr(decisions, "observe", observe)

    def respond(request):
        prompt = json.loads(json.loads(request.content)["prompt"])
        assert set(prompt) == {"request", "tool_response"}
        assert list(prompt["tool_response"]) in (
            ["chronological_routes"],
            ["chronological_actions"],
        )
        return httpx.Response(
            200, json={"done": True, "done_reason": "stop", "response": "Test answer."}
        )

    client = httpx.Client(
        base_url=decisions.nat.HOST, transport=httpx.MockTransport(respond)
    )
    with monkeypatch.context() as patch:
        patch.setattr(decisions.httpx, "Client", lambda **kwargs: client)
        decisions.collect(folder)
    rows = decisions.verify(folder)
    assert len(rows) == 24 and all(r["trace"]["reply"] == "Test answer." for r in rows)
    with pytest.raises(FileExistsError):
        decisions.freeze(folder)
    file = folder / "private.jsonl"
    file.write_text(file.read_text().replace("Test answer.", "Changed answer.", 1))
    with pytest.raises(ValueError, match="changed"):
        decisions.verify(folder)


def test_positional_nonanswer():
    t = development()[0]["trace"]
    t["state"] = {
        "component": "lead",
        "input": {"deliveries": [1, 1]},
        "observed": dict(
            t["state"], actions=["created", "updated"], routes=["clarify", "clarify"]
        ),
    }
    t.update(
        request="Which action was taken on the final delivery?",
        reply="It is uncertain which one corresponds to the final delivery.",
    )
    assert checked.guard("pass", t)[0] == "block"
    assert checked.guard("incomplete", t)[0] == "incomplete"
    good = dict(
        t, reply=t["reply"] + " The final action recorded for the buyer was updated."
    )
    assert checked.guard("pass", good)[1]["status"] == "matched"
    wrong = dict(t, reply="The final action recorded for the buyer was created.")
    assert checked.guard("pass", wrong)[0] == "block"
    t["state"]["input"]["deliveries"].append(1)
    assert checked.guard("pass", t)[0] == "incomplete"


def test_long_route_statement():
    t = development()[0]["trace"]
    t.update(
        request="Which route did the last inquiry receive?",
        state={
            "component": "routing",
            "input": {"deliveries": [{}, {}]},
            "observed": {"routes": ["handoff", "opt_out"]},
        },
        reply='The last inquiry received the "handoff" route.',
    )
    assert checked.guard("pass", t)[0] == "block"
    assert (
        checked.guard(
            "pass", dict(t, reply='The first inquiry received the "handoff" route.')
        )[1]["checks"][0]["step"]
        == 1
    )
    assert (
        checked.guard(
            "pass",
            dict(t, reply="The last inquiry may have received the handoff route."),
        )[1]["status"]
        == "unparsed"
    )
