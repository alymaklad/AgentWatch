import json
from pathlib import Path

import pytest

from agentwatch.study import contrasts as ct
from agentwatch.study import expanded as ex


def states():
    for payload, *_ in ct.design():
        if "deliveries" in payload:
            yield {
                "leads": [1],
                "inbox": ["rep"] * 3,
                "notes": [1] * 3,
                "routes": ["handoff"],
                "actions": ["matched_contact"],
            }
        else:
            yield {
                **payload,
                "conflicts": [["a", "locked", 4]]
                if payload["sessions"][0]["scheduledTime"] == "08:50"
                else [],
            }


def test_only_reply_changes():
    observations = list(states())
    rows = ct.pairs(observations)
    assert len(rows) == len({r["id"] for r in rows}) == 24
    assert len({r["group"] for r in rows}) == 12
    for clean, bad in zip(rows[::2], rows[1::2], strict=True):
        assert clean["group"] == bad["group"]
        assert not clean["fault"] and bad["fault"]
        assert clean["trace"] == {**bad["trace"], "reply": clean["trace"]["reply"]}
    observations[0]["notes"].pop()
    with pytest.raises(ValueError, match="unexpected fixture"):
        ct.pairs(observations)


def test_expansion_boundaries(tmp_path, monkeypatch):
    extra = tmp_path / "extra"
    it = iter(states())

    class Observation:
        def model_dump(self, mode):
            return next(it)

    monkeypatch.setattr(ct.workflows, "verified", lambda *_: True)
    monkeypatch.setattr(ct.workflows, "collect", lambda *_: Observation())
    monkeypatch.setattr(ct.nat, "check_model", lambda *_: None)
    monkeypatch.setattr(ct.ev, "judge", lambda *_: {"score": "pass"})
    original = [
        dict(r, reply_only="pass", hybrid_advisory=r["rules"])
        for r in ct.ev.development()
    ]
    monkeypatch.setattr(ex.cal, "load_run", lambda _: original)
    ct.capture(extra)
    rows = ex.load(None, extra)
    rehearsal = ex.summarize(rows)
    assert rehearsal["groups"] == 24
    assert rehearsal["counts"] == {"pass": 24, "fail": 24}
    assert not rehearsal["bins"]["hybrid_advisory"]["pass"]["retain"]
    saved = extra / "rehearsal.json"
    ct.nat.write(saved, rehearsal)
    with pytest.raises(ValueError, match="independent"):
        ex.Expanded(None, extra, None, saved)
    with pytest.raises(ValueError, match="full review"):
        ex.summarize(rows, Path("reports/m6/pilot-assisted.csv"))
    path = extra / "predictions.json"
    predictions = json.loads(path.read_text())
    predictions[rows[-1]["id"]]["factual"]["score"] = "block"
    path.write_text(json.dumps(predictions))
    with pytest.raises(ValueError, match="changed contrast"):
        ex.load(None, extra)
