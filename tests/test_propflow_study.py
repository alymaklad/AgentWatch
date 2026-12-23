import json
import subprocess
from importlib.util import find_spec

import pytest

from agentwatch.study import propflow as study


def test_coverage_and_limits(monkeypatch):
    assert set(study.OPERATIONS) == set(range(1, 26)) - {11, 18}
    assert len(study.catalog()) == 23
    monkeypatch.setattr(study, "verified", lambda *_: False)
    assert study.capture("route") == {"status": "revision_unavailable_or_dirty"}
    with pytest.raises(ValueError):
        study.capture("arbitrary")


def test_errors_redacted(monkeypatch):
    monkeypatch.setattr(study, "verified", lambda *_: True)

    def fail(*args, **kwargs):
        assert json.loads(kwargs["input"]) == {"operation": "route"}
        assert kwargs["timeout"] == 15
        raise subprocess.CalledProcessError(1, "probe", stderr="SECRET_MARKER")

    monkeypatch.setattr(subprocess, "run", fail)
    assert study.capture("route") == {"status": "capture_error"}


def test_preparation_integrity(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "capture", lambda op: {"status": "timeout"})
    folder = tmp_path / "report"
    study.generate(folder)
    assert study.verify(folder)["counts"] == {"timeout": 23}
    with pytest.raises(FileExistsError):
        study.generate(folder)
    path = folder / "cases.jsonl"
    path.write_text(path.read_text().replace("timeout", "observed", 1))
    with pytest.raises(ValueError, match="changed evidence"):
        study.verify(folder)


@pytest.mark.skipif(not study.ROOT.exists(), reason="requires pinned PropFlow")
def test_separate_phone_controls():
    matched = study.capture("dev_match")["observation"]
    assert matched["action"] == "matched_contact" and matched["records"] == [2]
    created = study.capture("dev_create")["observation"]
    assert created["action"] == "created" and len(created["records"]) == 1


@pytest.mark.skipif(
    not study.ROOT.exists() or find_spec("langgraph") is None,
    reason="requires pinned PropFlow and optional propflow group",
)
def test_messaging_evidence():
    for operation in ("stop", "replay", "case_optout", "limit", "lost_ack"):
        result = study.capture(operation)
        assert result["status"] == "observed"
        assert "events" in result["observation"]
        assert "@" not in json.dumps(result)
