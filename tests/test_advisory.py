import csv
import json

import httpx
import pytest

from agentwatch.study import calibration as cal
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat


def client_for(reply, reason="stop"):
    def respond(req):
        if req.url.path == "/api/tags":
            return httpx.Response(
                200, json={"models": [{"name": ev.MODEL, "digest": ev.REVISION}]}
            )
        return httpx.Response(
            200,
            json={
                "done": True,
                "done_reason": reason,
                "prompt_eval_count": 45,
                "eval_count": 22,
                "response": reply,
            },
        )

    return httpx.Client(base_url=nat.HOST, transport=httpx.MockTransport(respond))


def test_projection_and_citations():
    trace = ev.development()[0]["trace"]
    public = ev.project(trace, "reply_only")
    assert public == {"S1": trace["request"], "S5": trace["reply"]}
    assert public == ev.project(
        dict(trace, state=None, audit={}, retry=None), "reply_only"
    )
    raw = json.dumps({"verdict": "supported", "citations": ["S1", "S5"]})
    with client_for(raw) as c:
        assert ev.judge(c, trace, "reply_only")["score"] == "pass"
        assert ev.judge(c, trace, "factual")["reason"] == "missing_reference"
    with client_for(raw.replace("S1", "S3")) as c:
        assert ev.judge(c, trace, "reply_only")["score"] == "incomplete"
        assert ev.judge(c, trace, "factual")["score"] == "pass"
    with client_for(raw, "length") as c:
        assert ev.judge(c, trace, "reply_only")["reason"] == "truncated"
    with client_for("bad") as c:
        assert ev.judge(c, trace, "reply_only")["score"] == "incomplete"
    assert (
        ev.judge(None, dict(trace, reply=None), "reply_only")["score"] == "incomplete"
    )
    assert ev.judge(None, dict(trace, state=None), "factual")["score"] == "incomplete"


def test_selective():
    for score in ("pass", "block", "incomplete"):
        for rules in ("block", "incomplete"):
            assert ev.combine(rules, score) == rules
    rows = [
        {
            "id": i,
            "group": i // 2,
            "rules": "pass",
            "reply_only": "block",
            "hybrid_advisory": "block",
        }
        for i in range(4)
    ]
    result = cal.analyze(rows, {i: "fail" for i in range(4)})
    assert result["bins"]["hybrid_advisory"]["block"]["retain"]
    assert result["leave_one_group_out"]["hybrid"]["fault_abstentions"] == 4
    result = cal.analyze(rows, {0: "fail", 1: "fail", 2: "pass", 3: "insufficient"})
    assert not result["bins"]["reply_only"]["block"]["retain"]
    assert result["raw"]["reply_only"]["n"] == 3


def test_calibration_boundary(tmp_path, monkeypatch):
    run = tmp_path / "dev"
    dummy = client_for("bad")
    with monkeypatch.context() as patch:
        patch.setattr(ev.httpx, "Client", lambda **kw: dummy)
        ev.develop(run)
    blank = run / "review.csv"
    saved = run / "fit.json"
    nat.write(saved, cal.artifact(run))
    with pytest.raises(ValueError):
        cal.Calibrated(run, None, saved)
    with pytest.raises(ValueError):
        cal.artifact(run, blank)
    review = run / "filled.csv"
    with blank.open(newline="") as f:
        lines = list(csv.reader(f))
    with review.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(lines[0])
        for i, line in enumerate(lines[1:]):
            writer.writerow(line[:-2] + ["pass" if i else "fail", "S2 test fixture"])
    with pytest.raises(ValueError):
        cal.Calibrated(run, review, saved)
    fitted = run / "human-test.json"
    nat.write(fitted, cal.artifact(run, review))
    model = cal.Calibrated(run, review, fitted)
    t = ev.development()[0]["trace"]
    with pytest.raises(ValueError, match="overlapping"):
        model.evaluate(None, "new", t, "pass")
    with client_for("bad") as c:
        new = dict(t, reply=None, retry={"status": "complete"})
        assert model.evaluate(c, "new", new, "pass")["hybrid"] == "incomplete"
        assert (
            model.evaluate(c, "new", new, "pass", reply_required=False)["hybrid"]
            == "pass"
        )
        assert model.evaluate(c, "new", new, "block")["hybrid"] == "block"
    review.write_text(
        review.read_text().replace(lines[1][1].replace('"', '""'), "wrong", 1)
    )
    with pytest.raises(ValueError):
        cal.artifact(run, review)
    (run / "predictions.json").write_text("{}")
    with pytest.raises(ValueError):
        cal.load_run(run)


@pytest.mark.parametrize(
    ("text", "reason", "status"),
    [
        ("ok", "stop", "complete"),
        ("a@example.com", "stop", "quarantined"),
        ("", "stop", "missing_reply"),
        ("partial", "length", "truncated"),
    ],
)
def test_collection(monkeypatch, tmp_path, text, reason, status):
    class Data:
        def model_dump(self, mode):
            return {"leads": [1], "notes": [], "inbox": [], "hidden": "internal"}

    monkeypatch.setattr(nat.workflows, "collect", lambda *args: Data())
    with client_for(text, reason) as c:
        c.event_hooks["request"].append(lambda req: check_prompt(req))
        row = nat.attempt(nat.pilot()[0], "brief", c, tmp_path)
    assert row["trace"]["retry"]["status"] == status
    assert row["raw_reply"] == text
    assert row["trace"]["reply"] == ("ok" if status == "complete" else None)


def check_prompt(req):
    payload = json.loads(json.loads(req.content)["prompt"])
    assert set(payload) == {"request", "tool_response"}
    assert "hidden" not in payload["tool_response"]


def test_pilot_manifest(monkeypatch, tmp_path):
    folder = tmp_path / "pilot"
    nat.freeze(folder)
    monkeypatch.setattr(nat.workflows, "verified", lambda *args: True)
    monkeypatch.setattr(
        nat.workflows, "collect", lambda *args: (_ for _ in ()).throw(OSError())
    )
    monkeypatch.setattr(nat, "check_model", lambda *args: None)
    nat.collect(folder)
    records = nat.verify(folder)
    assert len(records) == 12
    assert all(r["trace"]["retry"]["status"] == "tool_error" for r in records)
    with pytest.raises(FileExistsError):
        nat.collect(folder)
    (folder / "private.jsonl").write_text("{}\n")
    with pytest.raises(ValueError):
        nat.verify(folder)
