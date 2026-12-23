import pytest

from scripts.aw18_owner import REPORT, apply_decisions, read


def example():
    assisted = read(REPORT / "assisted-phase2.csv")
    decisions = read(REPORT / "owner-decisions.csv")
    cases = {r["id"]: r["case"] for r in read(REPORT / "phase2-decisions.csv")}
    records = [
        {
            "id": k,
            "group": g,
            "trace": {
                "audit": {"events": [{"change": "insert", "date": "2026-01-04"}]}
            },
        }
        for k, g in cases.items()
    ]
    return assisted, decisions, records


def test_owner_review_preserves_both_sides_and_assisted_labels():
    original, votes, records = example()
    rows, result = apply_decisions(original, votes, records)
    assert result["counts"] == {"pass": 57, "fail": 60, "insufficient": 3}
    assert result["opposite_label_pairs"] == 57
    assert result["exceptions"] == {
        "holdout-14": ["fail", "insufficient"],
        "holdout-25": ["insufficient", "insufficient"],
        "holdout-43": ["fail", "fail"],
    }
    assert [r["assisted"] for r in rows] == [r["label"] for r in original]
    assert (
        len(
            [
                r
                for r in rows
                if r["case"] == "holdout-43" and "January 4" in r["reason"]
            ]
        )
        == 2
    )
    assert result["changed"] == 4


def test_reject_bad_votes_or_missing_scope_evidence():
    original, votes, records = example()
    for bad in [
        votes[:-1],
        votes + votes[:1],
        [{**votes[0], "case": "holdout-25"}, *votes[1:]],
    ]:
        with pytest.raises(ValueError):
            apply_decisions(original, bad, records)
    next(r for r in records if r["group"] == "holdout-43")["trace"]["audit"][
        "events"
    ] = []
    with pytest.raises(ValueError, match="scope evidence"):
        apply_decisions(original, votes, records)
