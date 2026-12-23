"""Build unscored component pairs from frozen observations and explicit contrasts."""

import json
from copy import deepcopy
from pathlib import Path

from agentwatch.history import digest
from agentwatch.study import prepare, propflow
from agentwatch.study.review import review_id

CONTRASTS = Path("eval/component-contrasts-v1.json")
REPORTS = Path("reports/m6")


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def sources(workflows, crm):
    workflow = prepare.verify(workflows)
    if (
        digest(workflow["cases"])
        != load(REPORTS / "preparation-summary.json")["cases_hash"]
    ):
        raise ValueError("unexpected workflow captures")
    if propflow.verify(crm) != load(REPORTS / "propflow-v2-summary.json"):
        raise ValueError("expected the approved PropFlow v2 capture")
    inputs = {}
    for row in workflow["cases"]:
        if row["status"] == "observed":
            key = row["group"]
            inputs[key] = load(workflows / f"{key}.json")
    if len(inputs) != 15:
        raise ValueError("incomplete workflow observations")
    for row in lines(crm / "cases.jsonl"):
        key = row["group"]
        if key in inputs or row["status"] != "observed":
            raise ValueError("invalid PropFlow observation")
        inputs[key] = {"observation": row["observation"]}
    return inputs


def alter(observation, changes):
    """A dotted path specifies the required original value and one replacement."""
    result = deepcopy(observation)
    for path, (old, new) in changes.items():
        keys = [int(p) if p.isdecimal() else p for p in path.split(".")]
        target = result
        for part in keys[:-1]:
            target = target[part]
        if digest(target[keys[-1]]) != digest(old) or digest(old) == digest(new):
            raise ValueError(f"invalid contrast at {path}")
        target[keys[-1]] = deepcopy(new)
    if result == observation:
        raise ValueError("no observable change")
    return result


def trace_for(request, source, observation, reply):
    state = deepcopy(observation)
    audit = {}
    for field in ("events", "trace"):
        if field in state:
            audit[field] = state.pop(field)
    if "inbox" in state:
        captured = [v for kind, v in audit["trace"] if kind == "capture"]
        if captured != state["inbox"]:
            raise ValueError("inbox and captured recipients disagree")
    if "input" in source:
        state = {"input": deepcopy(source["input"]), "observed": state}
    return {
        "request": request,
        "state": state,
        "audit": audit,
        "retry": {"elapsed_ms": None, "reason": "component snapshot only"},
        "reply": reply,
    }


def pair(task, setup, source, rule):
    key = task["group"]
    observation = source["observation"]
    reply_only = task["family"] == "unsupported_answer"
    if reply_only:
        if (
            set(rule) != {"replies"}
            or len(rule["replies"]) != 2
            or not all(isinstance(r, str) and r.strip() for r in rule["replies"])
        ):
            raise ValueError(f"{key} requires two replies")
        replies = rule["replies"]
        alternate = observation
    else:
        if set(rule) != {"changes"}:
            raise ValueError(f"{key} requires an outcome contrast")
        replies = (None, None)
        alternate = alter(observation, rule["changes"])
    # For factual questions, leave the answer-bearing setup out of the request.
    request = task["task"] if reply_only else f"{task['task']} {setup}."
    rows = []
    for fault, data, reply in zip(
        (False, True), (observation, alternate), replies, strict=True
    ):
        trace = trace_for(request, source, data, reply)
        rows.append(
            {
                "id": review_id(trace),
                "group": key,
                "adapter": task["adapter"],
                "family": task["family"],
                "fault": fault,
                "capture_hash": digest(source),
                "source": "scripted_reply"
                if reply_only
                else "synthetic_mutation"
                if fault
                else "observed",
                "trace": trace,
            }
        )
    if rows[0]["id"] == rows[1]["id"]:
        raise ValueError(f"{key} equivalent traces")
    return rows


def records(inputs):
    tasks, specs = propflow.approved_design()
    rules = load(CONTRASTS)
    if len(inputs) != 38 or inputs.keys() != rules.keys():
        raise ValueError("expected all 38 component captures")
    rows = []
    for task in tasks:
        key = task["group"]
        if key in inputs:
            rows.extend(pair(task, specs[key]["setup"], inputs[key], rules[key]))
    return rows
