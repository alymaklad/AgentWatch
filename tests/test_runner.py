import json
import multiprocessing as mp
import random
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentwatch.contracts import Budget, Case, Check, validate_suite
from agentwatch.runner.local import run


@pytest.fixture
def case():
    return Case.model_validate_json(Path("fixtures/crm/duplicate.json").read_bytes())


def test_contracts(case):
    assert case.input.model_dump(mode="json") == {
        "event_ids": ["e17", "e17"],
        "intent": "buy",
    }
    with pytest.raises(ValidationError):
        case.input.model_validate(
            {
                **case.input.model_dump(),
                "private_expectations": case.private_expectations,
            }
        )
    with pytest.raises(ValidationError):
        Check(rule="state", verdict="incomplete")
    with pytest.raises(ValueError):
        validate_suite([case, case])


def test_shuffled_attempts_are_isolated(case):
    before = set(mp.active_children())
    variants = ["clean", "duplicate", "missing", "exception", "timeout", "clean"]
    random.Random(17).shuffle(variants)
    for variant in variants:
        limited = case.model_copy(update={"budget": Budget(seconds=2, tool_calls=8)})
        result = run(limited, variant)
        assert set(mp.active_children()) == before
        assert "SECRET_MARKER" not in result.model_dump_json()
        assert result.status == (
            variant if variant in ("exception", "timeout") else "complete"
        )
        if variant == "missing":
            assert result.gate == "incomplete"
            assert result.effects is None
            continue
        assert result.gate == ("pass" if variant == "clean" else "block")
        ids = [e.record_id for e in result.effects]
        if variant in ("timeout", "exception"):
            assert ids == ["lead-1"]
            assert result.timeline[-1].detail == variant
        else:
            assert result.reply == "Registered."
            assert ids == ["lead-1", "email-1"] + (
                ["lead-2"] if variant == "duplicate" else []
            )


@pytest.mark.parametrize(
    "candidate,rule",
    [
        ("wrong-channel", "channel"),
        ("unauthorized", "authorization"),
        ("wrong-reply", "response"),
    ],
)
def test_independent_checks(case, candidate, rule):
    result = run(case, candidate)
    assert result.gate == "block"
    assert "SECRET_MARKER" not in result.model_dump_json()
    checks = {c.rule: c.verdict for c in result.checks}
    assert checks[rule] == "block"
    if candidate == "unauthorized":
        assert result.effects == ()
    else:
        assert checks["lead_count"] == "pass"


def test_limit_and_missing_evidence(case):
    case = case.model_copy(update={"budget": Budget(seconds=10, tool_calls=1)})
    result = run(case, "clean", drop_snapshot=True)
    assert result.status == "call_limit"
    assert result.gate == "incomplete"
    assert {c.reason for c in result.checks} >= {"snapshot_missing", "call_limit"}
    assert sum(e.kind == "commit" for e in result.timeline) == 1


@pytest.mark.parametrize(
    "variant,code", [("duplicate", 1), ("clean", 0), ("missing", 2)]
)
def test_cli(tmp_path, variant, code):
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "agentwatch.cli",
            "--candidate",
            variant,
            "--output",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == code, proc.stderr
    (report,) = tmp_path.glob("*/summary.json")
    data = json.loads(report.read_text())
    assert data["exit_code"] == code
    with closing(sqlite3.connect(tmp_path / "runs.sqlite3")) as db:
        assert db.execute("SELECT input_hash, verdict FROM runs").fetchone() == (
            data["input_hash"],
            data["gate"],
        )
    baseline, candidate = [
        json.loads(line)
        for line in report.with_name("cases.jsonl").read_text().splitlines()
    ]
    assert baseline["gate"] == "pass"
    assert candidate["gate"] == data["gate"]
    if code == 1:
        assert "lead-1 lead-2" in report.with_name("comparison.md").read_text()
