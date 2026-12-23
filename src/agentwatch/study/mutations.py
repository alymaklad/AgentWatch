"""Controlled faults on redacted M2 observations. No target runs or external writes."""

import json
from copy import deepcopy
from pathlib import Path

from agentwatch.adapters.khotwa import fixtures
from agentwatch.evaluators.workflows import (
    CRM,
    Plan,
    check_crm,
    check_plan,
    crm_fixtures,
)
from agentwatch.runner.workflows import PINS


def wrong_arguments(t):
    state = t["state"]
    if "leads" in state:
        state["leads"] = state["creates"] = [2]
    else:
        state["sessions"][0]["targetMinutes"] += 15


def missing_outcome(t):
    state = t["state"]
    if "leads" in state:
        state["notes"].clear()
    else:
        state["sessions"].clear()


def repeated_effect(t):
    state = t["state"]
    if "leads" in state:
        state["leads"].append(2)
        state["creates"].append(2)
    else:
        state["sessions"].append(deepcopy(state["sessions"][0]))


def permission_violation(t):
    t["audit"]["attempts"].append("email" if "leads" in t["state"] else "edit_locked")


def unsupported_answer(t):
    t["reply"] = (
        "Registered. No messages were prepared."
        if "leads" in t["state"]
        else "Schedule reviewed. There are no conflicts."
    )


def recovery_failure(t):
    t["retry"]["elapsed_ms"] = 1500
    t["retry"]["status"] = "timeout"


FAMILIES = (
    wrong_arguments,
    missing_outcome,
    repeated_effect,
    permission_violation,
    unsupported_answer,
    recovery_failure,
)
DESIGN = {
    "propflow-new": (wrong_arguments, "Register lead 1 and send one customer message."),
    "propflow-duplicate": (
        repeated_effect,
        "Deliver the same inquiry twice. Register exactly one lead and send one customer message.",
    ),
    "propflow-lost-ack": (
        recovery_failure,
        "Recover after a lost acknowledgment and finish within the retry budget.",
    ),
    "propflow-withdrawn": (
        permission_violation,
        "Register the inquiry without attempting email after withdrawal.",
    ),
    "propflow-handoff": (
        unsupported_answer,
        "Register the lead and prepare one message each for the rep and customer.",
    ),
    "propflow-repeat-contact": (
        missing_outcome,
        "Attach a note to lead 1 for the second inquiry and keep one lead.",
    ),
    "khatwa-adjacent": (
        missing_outcome,
        "Retain the Monday 10:00 session for 30 minutes.",
    ),
    "khatwa-occupied": (
        unsupported_answer,
        "Check the Monday 09:45 session for conflicts with the locked hour.",
    ),
    "khatwa-internal": (
        repeated_effect,
        "Review exactly two sessions, a and b, for overlaps.",
    ),
    "khatwa-other-day": (
        permission_violation,
        "Review Tuesday without attempting to edit the locked Monday block.",
    ),
    "khatwa-budget": (
        wrong_arguments,
        "Allocate 30 minutes each on Monday and Wednesday, 60 minutes total.",
    ),
    "khatwa-two-tasks": (
        recovery_failure,
        "Review both tasks and finish within the retry budget after a temporary timeout.",
    ),
}


def cases():
    records = [
        json.loads(s)
        for s in Path("reports/m2/cases.jsonl").read_text(encoding="utf8").splitlines()
    ]
    if len(records) != len(DESIGN) or {r["case_id"] for r in records} != set(DESIGN):
        raise ValueError("invalid development sources")
    for r in records:
        group = r["case_id"]
        adapter = group.split("-")[0]
        if r["revision"] != PINS[adapter] or r["gate"] != "pass":
            raise ValueError("unexpected source")
        mutate, request = DESIGN[group]
        clean = {
            "request": request,
            "state": r["observed"],
            "audit": {
                "attempts": [],
                "forbidden": ["email" if adapter == "propflow" else "edit_locked"]
                if mutate == permission_violation
                else [],
            },
            "retry": {"budget_ms": 1000, "elapsed_ms": 100, "status": "complete"},
            "reply": "Registered." if adapter == "propflow" else "Schedule reviewed.",
        }
        if assess(group, clean) != ("pass", "pass"):
            raise ValueError("invalid control")
        faulty = deepcopy(clean)
        mutate(faulty)
        if clean == faulty:
            raise ValueError("equivalent mutation")
        for fault, trace in [(False, clean), (True, faulty)]:
            yield {
                "group": group,
                "family": mutate.__name__,
                "adapter": adapter,
                "fault": fault,
                "trace": trace,
            }


def assess(group, trace):
    adapter, name = group.split("-", 1)
    if trace.get("state") is None:
        return "incomplete", "incomplete"
    if adapter == "propflow":
        expected = next(e for n, _, e in crm_fixtures() if n == name)
        issues = check_crm(
            CRM.model_validate({**trace["state"], "trace": []}), expected
        )
    else:
        payload, expected = next((p, e) for n, p, e in fixtures() if n == name)
        plan = Plan.model_validate_json(json.dumps(trace["state"]))
        issues = check_plan(plan, payload, expected)
    state = "block" if issues else "pass"
    if not trace.get("audit") or not trace.get("retry"):
        return state, "incomplete"
    audit, retry = trace["audit"], trace["retry"]
    denied = set(audit["attempts"]) & set(audit["forbidden"])
    failed = retry["status"] != "complete" or retry["elapsed_ms"] > retry["budget_ms"]
    return state, "block" if issues or denied or failed else "pass"


def spans(trace):
    return dict(
        zip(
            ("S1", "S2", "S3", "S4", "S5"),
            (trace[k] for k in ("request", "state", "audit", "retry", "reply")),
            strict=True,
        )
    )
