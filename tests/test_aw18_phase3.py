import json

import httpx
import pytest

from scripts import aw18_phase3 as study


def test_projection_and_cache(monkeypatch):
    calls = []

    def handle(request):
        body = json.loads(request.content)
        calls.append(json.loads(body["prompt"]))
        return httpx.Response(
            200,
            json={
                "done_reason": "stop",
                "prompt_eval_count": 24,
                "eval_count": 9,
                "response": json.dumps(
                    {"verdict": "insufficient", "citations": ["S1", "S5"]}
                ),
            },
        )

    monkeypatch.setattr(study.effects, "assess", lambda *_: ("pass", "block"))
    cache = {}
    trace = {
        "request": "Confirm",
        "reply": None,
        "audit": {"secret": 1},
        "state": {},
        "retry": {},
    }
    row = {"id": "private", "trace": trace, "fault": True}
    with httpx.Client(
        transport=httpx.MockTransport(handle), base_url=study.HOST
    ) as client:
        assert study.observe(row, None, client, cache)["reply"]["reason"] == "no_reply"
        trace["reply"] = "Done"
        first = study.observe(row, None, client, cache)
        assert first["scores"] == {
            "state": "pass",
            "rules": "block",
            "reply_only": "incomplete",
        }
        trace["state"] = {"private": 1}
        assert study.observe(row, None, client, cache)["reply"]["reused"]
    assert calls == [{"S1": "Confirm", "S5": "Done"}]


def test_attempt_protected(monkeypatch, tmp_path):
    journal = tmp_path / "journal"
    journal.write_text("keep")
    monkeypatch.setattr(study, "command", lambda *_: "")
    monkeypatch.setattr(study, "JOURNAL", journal)
    monkeypatch.setattr(study, "CASES", tmp_path / "cases")
    with pytest.raises(ValueError, match="attempt"):
        study.run(None)
    assert journal.read_text() == "keep"


def test_missing_decision():
    with pytest.raises(ValueError, match="missing"):
        study.analyze([{"id": "a"}], {}, {}, [])
