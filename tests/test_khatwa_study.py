import json
from pathlib import Path

import pytest

from agentwatch.study import khatwa, propflow
from agentwatch.study.prepare import design


def test_only_approved_fixtures_change():
    tasks, original = design()
    revised, specs = propflow.approved_design()
    assert tasks == revised
    assert [g for g in original if original[g] != specs[g]] == [
        "holdout-02",
        "holdout-06",
        "holdout-07",
        "holdout-12",
    ]
    assert "+12025550112" in specs["holdout-02"]["setup"]
    assert "+12025550116" in specs["holdout-06"]["setup"]
    assert specs["holdout-07"]["control"] == "2026-01-11"
    assert specs["holdout-12"]["control"] == "only ID 12 and no active IDs"


def test_preparation_coverage():
    tasks, specs = design()
    schedules = set(khatwa.catalog())
    crm = set(propflow.catalog())
    original = {g for g, r in specs.items() if r["capture"] == "workflow"}
    recovery = {t["group"] for t in tasks if t["family"] == "recovery_failure"}
    assert [len(g) for g in (schedules, crm, original, recovery)] == [12, 23, 15, 10]
    assert schedules | crm | original | recovery == set(specs)


def test_invalid_runtime_and_edited_artifacts(tmp_path, monkeypatch):
    monkeypatch.setattr(khatwa, "verified", lambda *_: True)
    monkeypatch.setattr(khatwa, "runtime_ready", lambda: False)
    folder = tmp_path / "run"
    khatwa.generate(folder)
    assert khatwa.verify(folder)["counts"] == {"missing_runtime": 12}
    with pytest.raises(FileExistsError):
        khatwa.generate(folder)
    path = folder / "cases.jsonl"
    path.write_text(path.read_text().replace("missing_runtime", "observed", 1))
    with pytest.raises(ValueError, match="changed evidence"):
        khatwa.verify(folder)


def test_capture_rejects_incomplete_data(monkeypatch):
    monkeypatch.setattr(khatwa, "verified", lambda *_: True)
    monkeypatch.setattr(khatwa, "runtime_ready", lambda: True)

    def run(*args, **kwargs):
        assert json.loads(kwargs["input"]) == {"operation": "read_only"}
        assert kwargs["timeout"] == 15
        return khatwa.subprocess.CompletedProcess(
            [], 0, '{"before":[],"after":[],"audit":[],"goalCount":1}'
        )

    monkeypatch.setattr(khatwa.subprocess, "run", run)
    assert khatwa.capture("read_only") == {"status": "capture_error"}


@pytest.mark.skipif(
    not Path(".agentwatch/khatwa-runtime/node_modules").exists(),
    reason="requires Khatwa study setup",
)
def test_development_schedule_replay():
    data = khatwa.capture("development")["observation"]
    assert data["before"] == data["after"]
    assert len(data["after"]) == 1 and data["after"][0]["scheduled_time"] == "06:15"
    assert [e["change"] for e in data["audit"]] == ["unchanged", "unchanged"]
