import json

import pytest

from scripts.aw18_revision import bundle, decisions


@pytest.fixture
def raw():
    path = bundle.OUT / "raw.json"
    if not path.exists():
        pytest.skip("private captures unavailable")
    return json.loads(path.read_text())


def test_missing_ack(raw):
    item = raw["inbox"]["single"]
    item["state"]["claim"]["status"] = "pending"
    with pytest.raises(ValueError, match="unconfirmed"):
        bundle.email(item, "single")


@pytest.mark.parametrize(
    ("field", "value"),
    [("message_id", "other"), ("channel", "sms"), ("receipt", "local-2")],
)
def test_unrelated_receipt(raw, field, value):
    item = raw["inbox"]["internal"]
    item["audit"]["receipts"][0][field] = value
    with pytest.raises(ValueError, match="unrelated"):
        bundle.email(item, "internal")


def test_duplicate_receipt_id(raw):
    item = raw["inbox"]["double"]
    item["audit"]["receipts"][1]["receipt"] = "local-1"
    with pytest.raises(ValueError, match="unconfirmed"):
        bundle.email(item, "double")


@pytest.mark.parametrize("section", ["audit", "after"])
def test_extra_day(raw, section):
    item = raw["week"][0]
    item[section].append({**item[section][0], "date": "2026-01-04"})
    with pytest.raises(ValueError, match="week"):
        bundle.calendar(item, False)


def test_revised_decisions(raw):
    rows, manifest = bundle.verify()
    report = decisions.REPORT
    assert (
        manifest == json.loads((report / "revision-audit.json").read_text())["evidence"]
    )
    prior = decisions.read(report / "phase2-decisions.csv")
    votes = decisions.read(report / "revision-review.csv")
    result = decisions.combine(rows, prior, votes)
    assert result == decisions.read(report / "revision-decisions.csv")
    assert sum(row in prior for row in result) == 114
    assert len({row["id"] for row in result}) == 120
    votes[0]["label"] = "insufficient"
    assert any(
        r["decision"] == "insufficient" for r in decisions.combine(rows, prior, votes)
    )
