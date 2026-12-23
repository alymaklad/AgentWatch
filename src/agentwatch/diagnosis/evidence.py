"""The model receives projections of a fixed development catalog, never file paths."""

import json
import re
from collections import defaultdict
from pathlib import Path

from agentwatch.history import digest

TOOLS = {
    "lead_count": "lead",
    "notifications": "email",
    "channel": "email",
    "state": "crm",
    "execution": "worker",
    "response": "reply",
    "authorization": "crm",
}
SOURCES = ("duplicate", "fixed", "missing")


def group_failures(rows):
    groups = defaultdict(list)
    for row in rows:
        for check in row["checks"]:
            if check["verdict"] != "pass":
                key = (check["rule"], TOOLS[check["rule"]], check["reason"])
                groups[key].append(row["attempt_id"])
    return dict(groups)


def fetch(source, repeat=1):
    if source not in SOURCES or repeat not in (1, 2):
        raise ValueError("unsupported development trace")
    path = Path("reports/m3", source, "cases.jsonl")
    if path.stat().st_size > 65536:
        raise ValueError("oversize trace")
    matches = [
        r
        for r in map(json.loads, path.read_text(encoding="utf8").splitlines())
        if r["role"] == "candidate" and r["repeat"] == repeat
    ]
    if len(matches) != 1 or matches[0]["case_id"] != "crm-duplicate-01":
        raise ValueError("unsupported case")
    row = matches[0]
    events = []
    if len(row["events"]) > 20:
        raise ValueError("too many events")
    for i, event in enumerate(row["events"], 1):
        if (
            event["id"] != f"candidate-crm-duplicate-01-{repeat}-{i}"
            or event["seq"] != i
        ):
            raise ValueError("bad event identity")
        if event["kind"] == "commit":
            if not re.fullmatch(r"(lead|email)-[1-9][0-9]?", event["detail"]):
                raise ValueError("unsafe record")
            events.append({"id": event["id"], "record": event["detail"]})
    return row, events


def related():
    examples = []
    source = Path("reports/m2/cases.jsonl")
    if source.stat().st_size > 65536:
        raise ValueError("oversize catalog")
    for row in map(json.loads, source.read_text(encoding="utf8").splitlines()):
        if row["case_id"] in (
            "propflow-duplicate",
            "propflow-lost-ack",
            "propflow-repeat-contact",
        ):
            state = row["observed"]
            examples.append(
                {
                    "case": row["case_id"],
                    "leads": len(state["leads"]),
                    "messages": len(state["inbox"]),
                }
            )
    return examples[:3]


def context():
    rows = [fetch("duplicate", n)[0] for n in (1, 2)]
    groups = group_failures(rows)
    key = ("lead_count", "lead", "lead_count_mismatch")
    if list(groups) != [key] or len(set(groups[key])) != 2:
        raise ValueError("unexpected failure cluster")
    row, events = fetch("duplicate")
    if [e["record"] for e in events] != ["lead-1", "email-1", "lead-2"]:
        raise ValueError("unexpected effect ledger")
    return {
        "family": "duplicate_delivery",
        "group": list(key),
        "occurrences": len(groups[key]),
        "trace_hash": digest(row),
        "input": "AA",
        "commits": events,
        "related": related(),
    }
