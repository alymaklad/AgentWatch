import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from agentwatch.study import prepare as study


def test_plan_is_complete_but_unscored(tmp_path):
    folder = tmp_path / "study"
    summary = study.prepare(folder)
    assert summary["counts"] == {"planned": 15, "adapter_gap": 45}
    assert summary["verified_pairs"] == 0 and summary["decision"] == "hold"
    assert len(summary["cases"]) == 60
    assert all("control" not in r and "mutation" not in r for r in summary["cases"])
    with pytest.raises(FileExistsError):
        study.prepare(folder)
    summary["cases"][10]["input_hash"] = "changed"
    (folder / "preparation.json").write_text(json.dumps(summary))
    with pytest.raises(ValueError, match="changed input"):
        study.verify(folder)


@pytest.mark.parametrize(
    "change", ["duplicate", "missing", "equivalent", "unsupported"]
)
def test_design_errors(tmp_path, change):
    lines = Path("eval/holdout-design-v1.tsv").read_text().splitlines()
    if change == "duplicate":
        lines[1] = lines[2]
    elif change == "missing":
        lines.pop()
    elif change == "equivalent":
        lines[1] = lines[1].replace("clarify", "rep_only")
    else:
        lines[1] = lines[1].replace("contact routing", "workflow")
    path = tmp_path / "design.tsv"
    path.write_text("\n".join(lines))
    with pytest.raises(ValueError):
        study.design(path)


def test_capture_failures_and_integrity(tmp_path, monkeypatch):
    folder = tmp_path / "study"
    monkeypatch.setattr(study, "verified", lambda root, pin: root.name == "khatwa")

    def collect(adapter, root, payload):
        assert set(payload) == {"sessions", "occupied", "budget"}
        if payload["budget"] == 25:
            raise subprocess.TimeoutExpired("node", 15)
        if payload["budget"] == 35:
            raise ValueError("private failure details")
        result = Mock()
        result.model_dump.return_value = {"sessions": payload["sessions"]}
        return result

    monkeypatch.setattr(study, "collect", collect)
    report = study.prepare(folder, True)
    assert report["counts"] == {
        "adapter_gap": 45,
        "revision_unavailable_or_dirty": 2,
        "timeout": 1,
        "capture_error": 1,
        "observed": 11,
    }
    assert "private failure" not in json.dumps(report)
    path = folder / "holdout-34.json"
    data = json.loads(path.read_text())
    data["observation"] = {}
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="changed observation"):
        study.verify(folder)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        study.verify(folder)
