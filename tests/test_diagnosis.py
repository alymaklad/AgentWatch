import json
from pathlib import Path

import pytest

from agentwatch.contracts import Case
from agentwatch.diagnosis import run as runner
from agentwatch.diagnosis.evidence import context, fetch, group_failures
from agentwatch.diagnosis.proposals import template, validate_batch


def test_development_scope_and_grouping():
    ctx = context()
    assert ctx["occurrences"] == 2 and len(ctx["related"]) == 3
    assert [e["record"] for e in ctx["commits"]] == ["lead-1", "email-1", "lead-2"]
    assert group_failures([fetch("fixed")[0]]) == {}
    assert list(group_failures([fetch("missing")[0]])) == [
        ("state", "crm", "snapshot_missing")
    ]
    for source in ("holdout", "../eval", "other"):
        with pytest.raises(ValueError):
            fetch(source)
    with pytest.raises(ValueError):
        fetch("duplicate", 3)
    assert all(
        key not in json.dumps(ctx)
        for key in (
            "private_expectations",
            "reply",
            "budget",
            "candidate_variant",
            "holdout",
        )
    )


def test_rejected_suggestions_are_redacted():
    ctx = context()
    p = template(ctx, "AAB")
    samples = [
        p,
        template(ctx, "BBA"),
        template(ctx, "AA"),
        {**p, "evidence": ["invented", "SECRET_MARKER"]},
        {**p, "private_expectations": "SECRET_MARKER"},
        {**p, "cause": "duplicate_email"},
        {**p, "leads": 1},
        {**p, "pattern": "SECRET_MARKER"},
        {**p, "approved": True},
    ]
    decisions = validate_batch(ctx, samples)
    assert decisions[0]["proposal"] == p
    assert [r["reject"] for r in decisions[1:]] == [
        "duplicate_scenario",
        "duplicate_scenario",
        "invalid_evidence",
        "unsafe_or_invalid_fields",
        "unsupported_cause",
        "invalid_assertion",
        "unsafe_or_invalid_fields",
        "unsafe_or_invalid_fields",
    ]
    assert "SECRET_MARKER" not in json.dumps(decisions)


def test_review_bound_to_evidence_input_and_assertions(tmp_path):
    ctx = context()
    p = template(ctx, "ABA")
    key = runner.expectation_key(ctx, p)
    outcome = runner.exercise(ctx, p, set())
    assert outcome["reproduced"] and not outcome["reviewed"]
    before, after = outcome["observations"]
    assert [before["gate"], after["gate"]] == ["block", "pass"]
    assert [
        sum(e["tool"] == "lead" for e in obs["effects"]) for obs in (before, after)
    ] == [3, 2]
    row = {**outcome, "proposal": p, "reviewed": True}
    assert runner.export_reviewed(tmp_path, ctx, [row], set()) == 0
    for changed in ({**p, "max_notifications": 1}, template(ctx, "ABB")):
        assert (
            runner.export_reviewed(tmp_path, ctx, [{**row, "proposal": changed}], {key})
            == 0
        )
    assert (
        runner.export_reviewed(tmp_path, {**ctx, "trace_hash": "new"}, [row], {key})
        == 0
    )
    assert (
        runner.export_reviewed(tmp_path, ctx, [{**row, "reproduced": False}], {key})
        == 0
    )
    assert runner.export_reviewed(tmp_path, ctx, [row, row], {key}) == 1
    (fixture,) = (tmp_path / "reviewed").glob("*.json")
    assert Case.model_validate_json(fixture.read_bytes()) == runner.as_case(p)


def test_measure_new_groups_from_observations(monkeypatch):
    ctx = context()

    def simulated(ctx, proposal, approved):
        return {"faults": [tuple(ctx["group"]), ("channel", "email", "channel_denied")]}

    monkeypatch.setattr(runner, "exercise", simulated)
    _, stats, _ = runner.benchmark(
        ctx, {"model": [template(ctx, p) for p in ("AAA", "AAB", "ABA")]}, set()
    )
    assert stats["model"]["additional_unique"] == 1
    assert stats["model"]["unique_reproduced"] == 2
    assert stats["model"]["redundant_reproductions"] == 4


def test_replay_offline(tmp_path, monkeypatch):
    monkeypatch.setattr(
        runner, "generate", lambda _: pytest.fail("model called during replay")
    )
    monkeypatch.setattr(runner, "load_reviews", set)
    folder = tmp_path / "pilot"
    assert runner.diagnose(folder) == 0
    report = json.loads((folder / "summary.json").read_text())
    assert report["distinct_scenarios"] == 4
    assert report["exported"] == 0 and not (folder / "reviewed").exists()
    assert report["metrics"]["model"] == report["metrics"]["template"]
    assert report["metrics"]["model"]["additional_unique"] == 0
    assert report["metrics"]["model"]["unique_reproduced"] == 1
    assert report["metrics"]["model"]["executed"] == 3
    assert len((folder / "results.jsonl").read_text().splitlines()) == 6
    stored = json.loads(Path("reports/m5/pilot.json").read_text())
    assert all("reject" in r for r in stored["model"])


def test_review_registry_rejects_changes(tmp_path, monkeypatch):
    entries = json.loads((runner.CATALOG / "reviews.json").read_text())
    monkeypatch.setattr(runner, "CATALOG", tmp_path)
    entry = entries[0]
    entry.update(decision="approved", reviewer="model")
    runner.write_json(tmp_path / "reviews.json", [entry])
    assert not runner.load_reviews()
    entry["reviewer"] = "project_owner"
    runner.write_json(tmp_path / "reviews.json", [entry])
    assert runner.load_reviews() == {entry["key"]}
    entry["proposal"]["pattern"] = "AAAA"
    runner.write_json(tmp_path / "reviews.json", [entry])
    with pytest.raises(ValueError, match="invalid review"):
        runner.load_reviews()
