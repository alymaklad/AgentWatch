import pytest

from scripts import compare_candidates as comparison


@pytest.mark.parametrize("keys", [("a",), ("a", "a"), ("b", "a", "b"), ("b", "c")])
def test_require_exact_coverage(keys):
    with pytest.raises(ValueError, match="ID"):
        comparison.indexed([{"id": k} for k in keys], {"a": 1, "b": 2})


def test_match_by_run_and_separate_close_calls(monkeypatch):
    monkeypatch.setattr(
        comparison.checked, "guard", lambda score, t: (score, {"status": "ok"})
    )
    monkeypatch.setattr(
        comparison.verify,
        "evaluate",
        lambda t, raw: {"score": raw, "reason": "example"},
    )

    def sample(variant):
        return {
            "group": "candidate-01",
            "variant": variant,
            "adapter": "propflow",
            "trace": {},
        }

    samples = {"a": sample("brief"), "b": sample("checked")}
    predictions = [
        {
            "id": "b",
            "factual": {"score": "block", "reason": "contradicted"},
            "raw": "pass",
        },
        {
            "id": "a",
            "factual": {"score": "pass", "reason": "supported"},
            "raw": "incomplete",
        },
    ]
    votes = [
        {"id": "a", "label": "fail", "close_call": "yes"},
        {"id": "b", "label": "pass", "close_call": "no"},
    ]
    rows = comparison.compare(samples, predictions, votes)
    assert [r["v1_result"] for r in rows] == ["miss", "false_alarm"]
    assert [r["v2_result"] for r in rows] == ["undecided", "agree"]
    assert all(map(comparison.flagged, rows))
    scores = comparison.summary(rows)
    assert scores["all"]["v2"]["fault_abstentions"] == 1
    assert scores["all"]["v2"]["n"] == 2
    assert scores["all"]["v2"]["recall"] == 0
    assert scores["excluding_close_calls"]["v2"]["n"] == 1
    assert scores["variant"]["checked"]["v1"]["fp"] == 1


def test_flag_even_unanimous_close_calls():
    row = {"close_call": "yes", "v1_result": "agree", "v2_result": "agree"}
    assert comparison.flagged(row)
    assert not comparison.flagged({**row, "close_call": "no"})
