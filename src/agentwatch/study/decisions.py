"""Frozen natural replies about recorded PropFlow routing and lead actions."""

import argparse
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

import httpx

from agentwatch.history import digest
from agentwatch.runner import workflows
from agentwatch.study import natural as nat
from agentwatch.study.claims import Routing
from agentwatch.study.review import review_id, worksheet


def tasks():
    form = {"qualification": {}, "match": None, "email": True}
    advisor = {**form, "qualification": {"reasons": ["customer_requested_human"]}}
    withdrawn = {**form, "qualification": {"opt_out": True}}
    match = {**form, "match": "matched"}
    offline = {**form, "email": False}
    items = [
        (
            "Which route was selected for the final inquiry in this batch?",
            [match, form],
        ),
        ("What was the first inquiry's route in the log?", [advisor, form, offline]),
        ("Which route did the last inquiry receive?", [offline, advisor, match]),
        (
            "What route did the workflow choose for the first inquiry?",
            [withdrawn, match, form],
        ),
        (
            "What is the final route in this sequence?",
            [advisor, withdrawn, form, offline],
        ),
        (
            "Report the last route taken in this batch of inquiries.",
            [form, match, advisor],
        ),
        ("What was the first action recorded for the buyer?", [1101, 1101, 1102]),
        ("Which action did the workflow record for the final delivery?", [1111, 1111]),
        ("What action did the system take on the last inquiry?", [1121, 1121, 1122]),
        ("Identify the initial action in the lead history.", [1131, 1132, 1133]),
        ("What is the last action in this lead history?", [1141, 1141, 1141]),
        ("Report the final action recorded for this buyer.", [1151, 1152, 1153, 1154]),
    ]
    result = []
    for i, (question, events) in enumerate(items, 1):
        routing = isinstance(events[0], dict)
        payload = {"deliveries": events}
        if not routing:
            payload.update(withdrawn=False, lose_ack=False, reasons=[])
        result.append(
            {
                "group": f"decisions-{i:02}",
                "adapter": "propflow",
                "component": "routing" if routing else "lead",
                "request": question,
                "input": payload,
            }
        )
    return result


def protocol():
    plan = nat.protocol()
    plan.update(
        split="decisions-v1",
        tasks=tasks(),
        pins={"propflow": workflows.PINS["propflow"]},
    )
    for f in [
        Path(__file__),
        Path("src/agentwatch/adapters/routing.py"),
        Path("src/agentwatch/study/claims.py"),
    ]:
        plan["files"][f.name] = nat.fingerprint(f)
    return plan


def observe(task, root):
    if task["component"] == "lead":
        return workflows.collect("propflow", root, task["input"]).model_dump(
            mode="json"
        )
    with TemporaryDirectory(prefix="aw-route-") as work:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "agentwatch.adapters.routing",
                str(root),
            ],
            input=json.dumps(task["input"]),
            capture_output=True,
            cwd=work,
            timeout=15,
            check=True,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "SYSTEMDRIVE"}
            },
            encoding="utf8",
        )
    return Routing.model_validate_json(result.stdout).model_dump()


def public_result(task, data):
    field = "routes" if task["component"] == "routing" else "actions"
    if len(data[field]) != len(task["input"]["deliveries"]):
        raise ValueError("incomplete history")
    return {"chronological_" + field: data[field]}


def attempt(task, variant, client, root):
    run = uuid4().hex
    start = monotonic()
    adapter = task["adapter"]
    trace = {"request": task["request"], "state": None, "audit": {}, "reply": None}
    raw = None
    usage = None
    status = "tool_error"
    try:
        data = observe(task, root)
        view = public_result(task, data)
        trace["state"] = {
            "input": task["input"],
            "observed": data,
            "component": task["component"],
        }
        trace["audit"] = {"tool_response": view}
        status = "model_error"
        response = (
            client.post(
                "/api/generate",
                json={
                    "model": nat.TARGET,
                    "system": nat.PROMPTS[variant],
                    "stream": False,
                    "options": nat.OPTIONS,
                    "prompt": json.dumps(
                        {"request": task["request"], "tool_response": view}
                    ),
                },
            )
            .raise_for_status()
            .json()
        )
        raw = response.get("response")
        usage = {k: response.get(k) for k in ("prompt_eval_count", "eval_count")}
        if not isinstance(raw, str) or not raw.strip():
            status = "missing_reply"
        elif response.get("done") is not True or response.get("done_reason") != "stop":
            status = "truncated"
        else:
            trace["reply"] = nat.redact(raw)
            status = "complete" if trace["reply"] else "quarantined"
    except (httpx.TimeoutException, subprocess.TimeoutExpired):
        status = "timeout"
    except (
        OSError,
        subprocess.SubprocessError,
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ):
        pass
    trace["retry"] = {
        "status": status,
        "elapsed_ms": round((monotonic() - start) * 1000),
        "retries": 0,
    }
    return {
        "run": run,
        "group": task["group"],
        "adapter": adapter,
        "variant": variant,
        "usage": usage,
        "trace": trace,
        "id": review_id(trace),
        "raw_reply": raw,
    }


def freeze(folder):
    folder.mkdir(parents=True, exist_ok=False)
    nat.write(folder / "protocol.json", protocol())


def frozen(folder):
    plan = protocol()
    if json.loads((folder / "protocol.json").read_text(encoding="utf8")) != plan:
        raise ValueError("changed follow-up plan")
    return plan


def manifest(folder, records, plan):
    return {
        "protocol": digest(plan),
        "attempts": len(records),
        "binding": digest(records),
        "review": nat.fingerprint(folder / "review.csv"),
        "start": nat.fingerprint(folder / "started.json"),
    }


def verify(folder):
    plan = frozen(folder)
    rows = [
        json.loads(line)
        for line in (folder / "private.jsonl").read_text(encoding="utf8").splitlines()
    ]
    if json.loads((folder / "manifest.json").read_text(encoding="utf8")) != manifest(
        folder, rows, plan
    ):
        raise ValueError("changed follow-up collection")
    expected = {(t["group"], v): t for t in plan["tasks"] for v in plan["prompts"]}
    if len(rows) != len(expected) or len({r["run"] for r in rows}) != len(rows):
        raise ValueError("invalid run coverage")
    for row in rows:
        task = expected.pop((row["group"], row["variant"]), None)
        trace = row["trace"]
        if (
            not task
            or task["adapter"] != row["adapter"]
            or task["request"] != trace["request"]
            or review_id(trace) != row["id"]
        ):
            raise ValueError("changed task")
        if trace["state"] is not None:
            state = trace["state"]
            if (
                state["component"] != task["component"]
                or state["input"] != task["input"]
                or trace["audit"]["tool_response"]
                != public_result(task, state["observed"])
            ):
                raise ValueError("changed evidence")
        complete = trace["retry"]["status"] == "complete"
        if (
            complete
            and (
                not trace["state"]
                or not trace["reply"]
                or nat.redact(row["raw_reply"]) != trace["reply"]
            )
        ) or (not complete and trace["reply"] is not None):
            raise ValueError("changed reply")
    return rows


def collect(folder):
    plan = frozen(folder)
    roots = {name: Path(".agentwatch", name).resolve() for name in plan["pins"]}
    if not all(workflows.verified(roots[k], pin) for k, pin in plan["pins"].items()):
        raise ValueError("unverified application")
    rows = []
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        nat.check_model(client, nat.TARGET, nat.REVISION)
        nat.write(
            folder / "started.json",
            {"at": datetime.now(UTC).isoformat(), "protocol": digest(plan)},
        )
        with (folder / "private.jsonl").open("x", encoding="utf8") as stream:
            for i, t in enumerate(plan["tasks"]):
                for v in list(plan["prompts"])[:: 1 if i % 2 == 0 else -1]:
                    row = attempt(t, v, client, roots[t["adapter"]])
                    stream.write(json.dumps(row) + "\n")
                    stream.flush()
                    rows.append(row)
                    print(len(rows), row["trace"]["retry"]["status"], flush=True)
    worksheet(folder / "review.csv", rows)
    nat.write(folder / "manifest.json", manifest(folder, rows, plan))
    verify(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "collect", "verify"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action == "freeze":
        freeze(args.folder)
    elif args.action == "collect":
        collect(args.folder)
    else:
        print(len(verify(args.folder)), "verified attempts")
