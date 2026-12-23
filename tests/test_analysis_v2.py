import json
import sqlite3
from contextlib import closing

import pytest

from agentwatch.adapters.consent_probe import ConsentDB
from agentwatch.history import digest
from agentwatch.study import evidence_v2 as evidence
from agentwatch.study import statistics as stats


@pytest.mark.parametrize(
    "raw,expected", [("+12025550101", "phone"), ("TEST@EXAMPLE.INVALID", "email")]
)
def test_key_provenance(raw, expected):
    with closing(sqlite3.connect(":memory:")) as db:
        conn = ConsentDB(db)
        db.execute(
            "INSERT INTO consents(contact_key,channel,status) VALUES(?,'email','opted_out')",
            (raw.lower(),),
        )
        conn.execute(
            "SELECT 1 FROM consents WHERE contact_key = ANY(%s) AND channel = %s AND status = 'opted_out' LIMIT 1",
            ([raw.lower()], "email"),
        )
        out = conn.evidence([raw])
        assert out == {
            "matched_key": expected,
            "channel": "email",
            "normalization_changed": raw != raw.lower(),
        }
        assert raw.lower() not in json.dumps(out)
        with pytest.raises(ValueError, match="unexpected"):
            conn.evidence(["different"])


@pytest.mark.skipif(
    not evidence.propflow.ROOT.exists(), reason="requires pinned PropFlow"
)
def test_real_capture_and_private_keys():
    checks = evidence.capture()
    assert checks["holdout-16"]["lookup"]["matched_key"] == "phone"
    assert checks["holdout-17"]["lookup"]["normalization_changed"] is True
    assert "@" not in json.dumps(checks) and "+" not in json.dumps(checks)


def test_same_result_distinct_paths_and_tamper():
    rows = []
    checks = {}
    for key, (_, kind, changed) in evidence.PROBES.items():
        checks[key] = {
            "lookup": {
                "matched_key": kind,
                "normalization_changed": changed,
                "channel": "email",
            },
            "original_result_hash": digest({"events": ["withdrawal"]}),
        }
        for fault in (False, True):
            trace = {
                "request": key,
                "audit": {"events": ["withdrawal"]},
                "state": {"sent": fault} if fault else {},
                "reply": None,
                "retry": {},
            }
            rows.append(
                {
                    "group": key,
                    "fault": fault,
                    "trace": trace,
                    "id": evidence.review_id(trace),
                }
            )
    revised = evidence.revise(rows, checks)
    assert len(evidence.availability(rows)["shared_nonrequest_groups"]) == 1
    assert evidence.availability(revised)["shared_nonrequest_groups"] == []
    assert all(a["id"] != b["id"] for a, b in zip(rows, revised, strict=True))
    checks["holdout-16"]["lookup"]["address"] = "private"
    with pytest.raises(ValueError, match="mismatch"):
        evidence.revise(rows, checks)


def test_intervals():
    assert stats.wilson(0, 0) is None
    assert stats.wilson(5, 10) == pytest.approx([0.236593, 0.763407], abs=1e-6)
    assert stats.wilson(0, 10)[1] == pytest.approx(0.277533, abs=1e-6)
    with pytest.raises(ValueError):
        stats.wilson(2, 1)


def miniature():
    rows = []
    for group in ["holdout-41", "holdout-45", "example"]:
        for fault in (False, True):
            a = "block" if fault and group != "example" else "pass"
            b = "incomplete" if group == "example" else "pass"
            rows.append(
                {
                    "group": group,
                    "adapter": "test",
                    "family": "demo",
                    "stratum": "absent" if group == "example" else "identical",
                    "fault": fault,
                    "scores": {"rules": a, "reply_only": b},
                }
            )
    return rows


def test_hand_counted_pairs():
    rows = miniature()
    expected = {r["group"] for r in rows}
    result = stats.analyze(rows, expected)
    assert result["overall"]["rules"]["recall"] == pytest.approx(2 / 3)
    assert result["overall"]["reply_only"]["precision"] is None
    assert result["overall"]["reply_only"]["fault_abstentions"] == 1
    comparison = result["comparison"]
    assert "absent" not in comparison["by_stratum"]
    assert result["stratum"]["absent"]["reply_only"]["clean_abstentions"] == 1
    diff = comparison["all_descriptive"]["recall"]
    assert diff["per_group"]["units"] == 3
    assert diff["per_group"]["difference_pp"] == pytest.approx(200 / 3)
    assert diff["equal_mechanism_weight"] == {
        "units": 2,
        "left": 0.5,
        "right": 0,
        "difference_pp": 50,
        "interval95_pp": [0, 100],
    }
    assert result == stats.analyze(list(reversed(rows)), expected)
    with pytest.raises(ValueError, match="incomplete"):
        stats.analyze(rows[:-1], expected)
    rows[-1]["scores"]["reply_only"] = "block"
    with pytest.raises(ValueError, match="abstain"):
        stats.analyze(rows, expected)


def test_join_requires_explicit_labels():
    rows = [
        {"group": "a", "adapter": "test", "family": "demo", "id": "x", "fault": True}
    ]
    args = (rows, {"a": "absent"})
    with pytest.raises(ValueError, match="coverage"):
        stats.join_decisions(*args, {}, {"x": {}})
    with pytest.raises(ValueError, match="unresolved"):
        stats.join_decisions(*args, {"x": "insufficient"}, {"x": {}})
    assert not stats.join_decisions(*args, {"x": "pass"}, {"x": {}})[0]["fault"]


def test_leading_questions_stay_in_original_denominators():
    groups = ["holdout-22", "holdout-55", "holdout-52"]
    rows = [
        dict(row, group=groups[i // 2], stratum="scripted")
        for i, row in enumerate(miniature())
    ]
    report = stats.analyze(rows, groups)
    assert report["stratum"]["scripted"]["rules"]["n"] == 6
    sensitivity = report["scripted_without_22_55"]
    assert sensitivity["groups"] == 1
    assert sensitivity["methods"]["rules"]["n"] == 2
    assert sensitivity["comparison"]["recall"]["per_group"]["interval95_pp"] is None
