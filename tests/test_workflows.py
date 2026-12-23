import json
import subprocess
from pathlib import Path

import pytest

from agentwatch.adapters.khotwa import fixtures
from agentwatch.evaluators.workflows import Plan, check_crm, check_plan, crm_fixtures
from agentwatch.runner import workflows


def test_duplicate_and_wrong_recipient():
    _, _, expected = next(crm_fixtures())
    wrong = expected.model_copy(update={"leads": [1, 2], "inbox": ["rep"]})
    errors = check_crm(wrong, expected)
    assert len(errors) == 2
    assert "observed [1, 2]" in errors[0]


def test_schedule_with_missed_overlap_and_changed_constraints():
    _, payload, expected = list(fixtures())[1]
    plan = Plan.model_validate(
        {
            "sessions": payload["sessions"],
            "occupied": payload["occupied"],
            "conflicts": [],
        }
    )
    plan = plan.model_copy(
        update={
            "sessions": [plan.sessions[0].model_copy(update={"targetMinutes": 20})],
            "occupied": [],
        }
    )
    errors = check_plan(plan, payload, expected)
    assert len(errors) == 3
    assert "locked" in errors[0] and "30 min" in errors[1] and "overlap" in errors[2]


def test_secret_field_rejected(monkeypatch, tmp_path):
    name, payload, expected = next(crm_fixtures())
    output = {**expected.model_dump(), "extra": {"key": "SECRET_MARKER"}}
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess([], 0, json.dumps(output)),
    )
    row = workflows.trial("propflow", tmp_path, name, payload, expected, True)
    assert row["gate"] == "incomplete"
    assert "SECRET_MARKER" not in json.dumps(row)


def test_unavailable_targets(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert workflows.run_workflows(tmp_path) == 2
    summary = next(tmp_path.glob("*/summary.json"))
    assert json.loads(summary.read_text())["counts"]["incomplete"] == 12


@pytest.mark.skipif(
    not all(Path(".agentwatch", key).exists() for key in workflows.PINS),
    reason="run scripts/setup_workflows.py first",
)
def test_pinned_workflows(tmp_path):
    assert workflows.run_workflows(tmp_path) == 0
    raw = next(tmp_path.glob("*/cases.jsonl")).read_text()
    assert "SECRET_MARKER" not in raw and "example.invalid" not in raw
    rows = [json.loads(line) for line in raw.splitlines()]
    assert len({row["case_id"] for row in rows}) == 12
    for row in rows:
        assert row["gate"] == "pass"
        events = row["events"]
        assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
        assert [e["at"] for e in events] == sorted(e["at"] for e in events)
        assert len({e["id"] for e in events}) == len(events)
        if row["case_id"] == "propflow-lost-ack":
            assert [e["kind"] for e in events] == [
                "request",
                "attempt",
                "commit",
                "capture",
                "complete",
            ]
