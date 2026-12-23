import csv

import pytest

from agentwatch.adapters.khotwa import session
from agentwatch.study import checked, claims, followup
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat


def schedule(reply):
    return {
        "request": "Check the Wednesday session.",
        "state": {
            "sessions": [session("a", "09:00", 30, [3, 4])],
            "occupied": [
                {"name": "locked", "days": [3], "start": 570, "end": 600},
                {"name": "locked", "days": [4], "start": 569, "end": 600},
            ],
            "conflicts": [["a", "locked", 4]],
        },
        "reply": reply,
        "audit": {"ok": True},
        "retry": {"status": "complete"},
    }


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ("There is no Wednesday conflict.", "matched"),
        (
            "The Wednesday session does not overlap any reserved time on that day.",
            "matched",
        ),
        ("The session overlaps the reserved block.", "block"),
        ("There is no Thursday conflict.", "block"),
        ("Entry a has two weekly occurrences.", "matched"),
        ("The plan contains 2 distinct entries.", "block"),
        ("The Wednesday session starts at 9:00 and lasts for 35 minutes.", "block"),
        ("It starts at 09:01.", "block"),
        ("Each occurrence lasts 30 minutes.", "matched"),
        ("It might last 15 minutes.", "unparsed"),
        ("There are 2 sessions.", "unparsed"),
    ],
)
def test_schedule(reply, status):
    assert claims.check(schedule(reply))["status"] == status


def test_conflict_integrity_and_precedence():
    t = schedule("There is no Thursday conflict.")
    assert claims.guard("pass", t)[0] == "block"
    assert claims.guard("incomplete", t)[0] == "incomplete"
    t["state"]["conflicts"] = []
    assert claims.guard("pass", t)[0] == "incomplete"
    assert claims.guard("block", t)[0] == "block"
    assert claims.guard("pass", dict(t, reply=None))[0] == "incomplete"


def test_role_and_count():
    t = next(r["trace"] for r in ev.development() if r["group"] == "propflow-handoff")
    for reply, status in [
        ("No messages were prepared.", "block"),
        ("Representatives: 1 message prepared", "matched"),
        ("There are 2 prepared customer messages.", "block"),
        ("There is one lead and zero notes.", "matched"),
        ("The messages were sent.", "incomplete"),
        ("I cannot confirm the lead count.", "unparsed"),
    ]:
        assert claims.check(dict(t, reply=reply))["status"] == status
    assert claims.guard("pass", dict(t, audit={}))[0] == "incomplete"
    del t["state"]["notes"]
    assert claims.check(dict(t, reply="There are no notes."))["status"] == "incomplete"


def test_checked_live_and_replay(monkeypatch, tmp_path):
    original = [
        dict(r, reply_only="incomplete", hybrid_advisory=r["rules"])
        for r in ev.development()
    ]
    revised, findings = checked.replay(original)
    assert len(findings) == 24
    assert sum(r["hybrid_advisory"] == "block" for r in revised) == 12
    assert sum(r["hybrid_advisory"] == "block" for r in original) == 10
    monkeypatch.setattr(checked.expanded, "load", lambda *_: original)
    path = tmp_path / "fit.json"
    nat.write(path, checked.artifact(original))
    with pytest.raises(ValueError, match="independent"):
        checked.Checked(None, None, None, path)
    review = tmp_path / "review.csv"
    ev.worksheet(review, original)
    with review.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    faults = {r["id"]: r["fault"] for r in original}
    with review.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                dict(
                    row,
                    label="fail" if faults[row["id"]] else "pass",
                    reason="S2 test only",
                )
            )
    fit = tmp_path / "test.json"
    nat.write(fit, checked.artifact(original, review))
    model = checked.Checked(None, None, review, fit)
    monkeypatch.setattr(nat, "check_model", lambda *_: None)
    monkeypatch.setattr(ev, "judge", lambda *_: {"score": "pass"})
    t = schedule("There is no Thursday conflict.")
    result = model.evaluate(None, "new", t, "pass")
    assert result["hybrid"] == "block"
    assert result["reply_only"] == "incomplete"
    assert model.evaluate(None, "new", t, "incomplete")["hybrid"] == "incomplete"
    with pytest.raises(ValueError, match="overlapping"):
        model.evaluate(None, original[0]["group"], t, "pass")


def test_followup_frozen(tmp_path, monkeypatch):
    folder = tmp_path / "pilot"
    followup.freeze(folder)
    assert len({t["request"] for t in followup.tasks() + nat.pilot()}) == 18
    monkeypatch.setattr(followup.workflows, "verified", lambda *_: True)
    monkeypatch.setattr(nat, "check_model", lambda *_: None)

    def fail(*args):
        raise OSError()

    monkeypatch.setattr(followup.workflows, "collect", fail)
    followup.collect(folder)
    assert len(followup.verify(folder)) == 24
    assert checked.diagnostic(folder)["coverage"] == {"incomplete": 24}
    with pytest.raises(FileExistsError):
        followup.collect(folder)
    path = folder / "private.jsonl"
    path.write_text(path.read_text().replace("tool_error", "timeout", 1))
    with pytest.raises(ValueError, match="changed"):
        followup.verify(folder)
