"""Regression coverage for the project owner's four M5 approvals."""

import json
from pathlib import Path

import pytest

from agentwatch.contracts import Case, Effect
from agentwatch.diagnosis import run as diagnosis
from agentwatch.evaluators.state import evaluate
from agentwatch.runner.local import run

REVIEWED = Path("fixtures/crm/reviewed")
PATTERNS = ("AAA", "AAB", "ABA", "AAAA")


def test_reviewed_files_match_approval_ledger():
    approvals = diagnosis.load_reviews()
    registry = json.loads((diagnosis.CATALOG / "reviews.json").read_text())
    expected = [
        diagnosis.as_case(row["proposal"])
        for row in registry
        if row["key"] in approvals
    ]
    assert len(expected) == len(PATTERNS)
    assert {"".join(c.input.event_ids) for c in expected} == set(PATTERNS)
    assert {p.stem for p in REVIEWED.glob("*.json")} == {c.case_id for c in expected}
    for case in expected:
        assert (
            Case.model_validate_json((REVIEWED / f"{case.case_id}.json").read_bytes())
            == case
        )


@pytest.mark.parametrize("pattern", PATTERNS)
def test_approved_delivery_order(pattern):
    case = Case.model_validate_json(
        (REVIEWED / f"crm-replay-{pattern.lower()}.json").read_bytes()
    )
    buggy = run(case, "duplicate")
    fixed = run(case, "clean")
    assert buggy.reply == fixed.reply == "Registered."
    assert buggy.gate == "block"
    assert [c.reason for c in buggy.checks if c.verdict != "pass"] == [
        "lead_count_mismatch"
    ]
    assert fixed.gate == "pass"
    assert [e.inquiry for e in buggy.effects if e.tool == "lead"] == [
        1 if x == "A" else 2 for x in pattern
    ]
    assert [e.inquiry for e in fixed.effects if e.tool == "lead"] == list(
        range(1, len(set(pattern)) + 1)
    )
    for i in range(1, len(set(pattern)) + 1):
        assert sum(e.tool == "email" and e.inquiry == i for e in fixed.effects) <= 1


@pytest.mark.parametrize(
    ("tool", "reason"),
    [
        ("lead", "lead_assignment_mismatch"),
        ("email", "notification_assignment_mismatch"),
    ],
)
def test_correct_totals_cannot_hide_misassigned_effects(tool, reason):
    snapshot = tuple(
        Effect(tool=kind, record_id=f"{kind}-{i}", inquiry=1 if kind == tool else i)
        for kind in ("lead", "email")
        for i in (1, 2)
    )
    checks = evaluate(snapshot, expected_leads=2, max_notifications=2, inquiry_count=2)
    assert [c.reason for c in checks if c.verdict == "block"] == [reason]
