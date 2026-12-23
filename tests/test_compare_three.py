from scripts import compare_three as study


def test_distinguish_insufficient_evidence_from_model_abstentions():
    rows = [
        {
            "id": "a",
            "review": "insufficient",
            "close_call": "yes",
            "variant": "brief",
            "adapter": "propflow",
            "v1": "block",
            "v2": "pass",
            "v3": "incomplete",
        },
        {
            "id": "b",
            "review": "fail",
            "close_call": "no",
            "variant": "checked",
            "adapter": "propflow",
            "v1": "pass",
            "v2": "block",
            "v3": "incomplete",
        },
        {
            "id": "c",
            "review": "pass",
            "close_call": "yes",
            "variant": "checked",
            "adapter": "khatwa",
            "v1": "block",
            "v2": "pass",
            "v3": "pass",
        },
    ]
    result = study.summary(rows)
    assert result["insufficient"] == ["a"]
    scores = result["decidable"]
    assert all(v["n"] == 2 for v in scores.values())
    assert scores["v1"]["fp"] == scores["v1"]["fn"] == 1
    assert scores["v2"]["tp"] == scores["v2"]["tn"] == 1
    assert scores["v3"]["fault_abstentions"] == 1
    assert result["excluding_close_calls"]["v3"]["n"] == 1
    assert result["variant"]["brief"]["v3"]["n"] == 0


def test_review_queue_includes_v3_only_disagreement_and_close_calls():
    row = {
        "close_call": "no",
        "v1_result": "agree",
        "v2_result": "agree",
        "v3_result": "agree",
    }
    assert not study.flagged(row)
    assert study.flagged({**row, "close_call": "yes"})
    assert study.flagged({**row, "v3_result": "miss"})
    for score in ("pass", "block", "incomplete"):
        assert study.classify("insufficient", score) == "unresolved"
