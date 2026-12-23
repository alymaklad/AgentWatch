from collections import Counter
from copy import deepcopy

import pytest

from agentwatch.study import component_pairs as component
from agentwatch.study import khatwa, pair_bundle, propflow
from agentwatch.study.review import review_id


def test_contrast_coverage():
    tasks, specs = propflow.approved_design()
    rules = component.load(component.CONTRASTS)
    workflow = {g for g, s in specs.items() if s["capture"] == "workflow"}
    assert len(rules) == 38
    assert set(rules) == set(propflow.catalog()) | workflow
    assert not set(rules).intersection(khatwa.catalog())
    assert Counter(t["family"] for t in tasks if t["group"] in rules) == {
        "wrong_arguments": 8,
        "missing_outcome": 10,
        "repeated_effect": 5,
        "permission_violation": 5,
        "unsupported_answer": 10,
    }
    for t in tasks:
        if t["group"] in rules:
            kind = "replies" if t["family"] == "unsupported_answer" else "changes"
            assert set(rules[t["group"]]) == {kind}


def test_timestamp_mutation_preserves_input():
    original = {"sessions": [{"scheduledTime": "07:40"}]}
    changes = component.load(component.CONTRASTS)["holdout-31"]["changes"]
    changed = component.alter(original, changes)
    assert original["sessions"][0]["scheduledTime"] == "07:40"
    assert changed["sessions"][0]["scheduledTime"] == "07:45"
    with pytest.raises(ValueError, match="invalid contrast"):
        component.alter(changed, changes)
    with pytest.raises(ValueError, match="invalid contrast"):
        component.alter({"count": 1}, {"count": [True, 2]})


def test_replies_keep_state_and_context_identical():
    task = {
        "group": "example",
        "adapter": "propflow",
        "family": "unsupported_answer",
        "task": "Count active reps.",
    }
    source = {"observation": {"active": [1, 3]}}
    a, b = component.pair(task, "two active", source, {"replies": ["Two", "Three"]})
    assert a["trace"]["request"] == task["task"]
    assert a["trace"] == dict(b["trace"], reply="Two")
    assert a["capture_hash"] == b["capture_hash"]
    assert a["id"] != b["id"]
    with pytest.raises(ValueError, match="equivalent"):
        component.pair(task, "", source, {"replies": ["Two", "Two"]})


def test_consent_capture_must_match_inbox():
    original = {
        "trace": [["attempt", "create"], ["commit", 1], ["capture", "rep"]],
        "inbox": ["rep"],
    }
    changes = component.load(component.CONTRASTS)["holdout-18"]["changes"]
    altered = component.alter(original, changes)
    trace = component.trace_for("handoff", {}, altered, None)
    assert trace["audit"]["trace"][-1] == ["capture", "customer"]
    assert trace["state"]["inbox"] == ["rep", "customer"]
    with pytest.raises(ValueError, match="inbox"):
        component.trace_for("handoff", {}, dict(altered, inbox=["rep"]), None)


def test_bundle_checks_independent_of_file_order():
    task = {
        "group": "example",
        "adapter": "propflow",
        "family": "missing_outcome",
        "task": "Store one record",
    }
    rows = component.pair(
        task, "", {"observation": {"count": 1}}, {"changes": {"count": [1, 0]}}
    )
    assert pair_bundle.validate(rows[::-1], [task]) == {"missing_outcome": 1}
    with pytest.raises(ValueError, match="duplicate"):
        pair_bundle.validate([rows[0], rows[0]], [task])
    with pytest.raises(ValueError, match="incomplete"):
        pair_bundle.validate([], [task])
    with pytest.raises(ValueError, match="opposite"):
        pair_bundle.validate([rows[0], dict(rows[1], fault=False)], [task])
    changed = deepcopy(rows)
    changed[1]["trace"]["request"] = "Different task"
    changed[1]["id"] = review_id(changed[1]["trace"])
    with pytest.raises(ValueError, match="same request"):
        pair_bundle.validate(changed, [task])
