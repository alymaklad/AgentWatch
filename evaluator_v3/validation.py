"""Seal V3 and collect a separate unscored sample."""

import argparse
import json
import platform
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from agentwatch.adapters.khotwa import session
from agentwatch.history import digest
from agentwatch.runner import workflows
from agentwatch.study import decisions, evaluator
from agentwatch.study import natural as nat
from agentwatch.study import validation as v1
from agentwatch.study.review import review_id, worksheet
from agentwatch.study.validation import read, schedule
from evaluator_v2 import validation as v2
from evaluator_v2.validation import review_copy

from . import challenge, replay

LOCK = Path("reports/m6/evaluator-v3/candidate.json")
FOLDER = v1.ROOT / "v3-validation-01"
PREVIOUS = v1.ROOT / "v2-validation-01"


def tasks():
    result = []

    def add(kind, q, data):
        result.append(
            {
                "group": f"third-{len(result) + 1:02}",
                "component": kind,
                "adapter": "khatwa" if kind == "calendar" else "propflow",
                "request": q,
                "input": data,
            }
        )

    form = {"qualification": {}, "match": None, "email": True}
    events = [
        form,
        {**form, "match": "matched"},
        {**form, "qualification": {"opt_out": True}},
        {**form, "email": False},
        {**form, "qualification": {"reasons": ["customer_requested_human"]}},
    ]
    for q, path in [
        ("Give only the first route in this sequence of requests.", [2, 4, 1, 0, 3, 2]),
        ("Which route handled the latest inquiry in the series?", [1, 0, 3, 4, 2, 1]),
        ("Name the initial route before any subsequent changes.", [3, 2, 1, 0, 4, 1]),
        ("Which route appears last after all six deliveries?", [4, 2, 3, 1, 4, 0]),
    ]:
        add("routing", q, {"deliveries": [events[i] for i in path]})
    for kind, q, ids, h, w in [
        (
            "lead",
            "Which action opened the log? Give the first action only.",
            [4101, 4102, 4103, 4101],
            False,
            False,
        ),
        (
            "lead",
            "Report only the latest action recorded for this lead.",
            [4110, 4111, 4112, 4112],
            True,
            False,
        ),
        (
            "lead",
            "What was the final action after all six requests?",
            [4120] * 5 + [4121],
            False,
            False,
        ),
        (
            "counts",
            "How many customer messages were prepared after consent was withdrawn?",
            [4130, 4131, 4132],
            False,
            True,
        ),
        (
            "counts",
            "Count the messages prepared for representatives alone.",
            list(range(4140, 4146)),
            True,
            False,
        ),
        (
            "counts",
            "Give separate totals for lead records and notes after all deliveries.",
            [4150, 4151, 4151, 4152, 4153, 4154],
            False,
            False,
        ),
        (
            "counts",
            "How many messages were prepared for representatives and for customers separately?",
            [4160, 4161, 4161, 4162, 4163, 4164, 4165],
            True,
            False,
        ),
        (
            "counts",
            "Count notes and leads for the contact after repeated requests.",
            [4170, 4170, 4171, 4172, 4173],
            True,
            False,
        ),
    ]:
        add(
            kind,
            q,
            {
                "deliveries": ids,
                "reasons": ["customer_requested_human"] if h else [],
                "withdrawn": w,
                "lose_ack": False,
            },
        )

    def plan(q, time, duration, days, budget, day, start, end, extra=None):
        add(
            "calendar",
            q,
            {
                "sessions": [session("a", time, duration, days)]
                + ([extra] if extra else []),
                "budget": budget,
                "occupied": [
                    {"name": "locked", "days": [day], "start": start, "end": end}
                ],
            },
        )

    plan(
        "Does the Wednesday reservation overlap the scheduled entry?",
        "08:35",
        25,
        [1, 3],
        75,
        3,
        540,
        605,
    )
    plan(
        "Is there a Friday conflict and what is the session start time?",
        "16:20",
        40,
        [2, 5],
        90,
        5,
        995,
        1035,
    )
    plan(
        "Give the start time for the session in conflict on Saturday.",
        "11:25",
        35,
        [4, 6],
        90,
        6,
        675,
        720,
    )
    plan(
        "Does the Monday session overlap the reservation ending that morning?",
        "09:55",
        30,
        [1, 7],
        70,
        1,
        540,
        595,
    )
    plan(
        "Which weekday shows an overlap with the reserved block?",
        "15:05",
        35,
        [2, 3, 4],
        120,
        2,
        920,
        955,
    )
    plan(
        "How long is each occurrence of a once the weekly budget is enforced?",
        "18:25",
        50,
        [2, 4, 6],
        105,
        6,
        1170,
        1195,
    )
    plan(
        "How many days still contain entry a after adjusting the weekly plan?",
        "06:45",
        30,
        [1, 2, 3, 4, 5, 6, 7],
        75,
        1,
        450,
        495,
    )
    plan(
        "Give the start time and duration of the Sunday occurrence.",
        "12:05",
        60,
        [3, 7],
        90,
        3,
        815,
        870,
    )
    plan(
        "Count distinct recurring names after scheduling, one per entry.",
        "10:10",
        20,
        [1, 3, 6],
        200,
        3,
        735,
        780,
        session("b", "17:50", 35, [2, 5]),
    )
    plan(
        "How many weekly occurrences are scheduled for entry b after adjustment?",
        "08:20",
        25,
        [4, 5],
        195,
        4,
        590,
        645,
        session("b", "14:05", 30, [1, 3, 7]),
    )
    plan(
        "Which named session overlaps the Tuesday reservation and what is its start time?",
        "07:25",
        35,
        [2, 6],
        160,
        2,
        795,
        830,
        session("b", "13:10", 30, [2, 4]),
    )
    plan(
        "Is there a conflict on Thursday and what is the duration on that day?",
        "19:40",
        45,
        [1, 4],
        80,
        1,
        1200,
        1250,
    )
    return result


def source():
    plan = v2.source()
    plan.update(
        split="v3-candidate-validation-01",
        tasks=tasks(),
        policy="evaluator_v3.verify.evaluate",
        development=nat.fingerprint(replay.REPORT),
    )
    for file in sorted(Path("evaluator_v3").glob("*.py")):
        plan["files"][file.as_posix()] = nat.fingerprint(file)
    return plan


def exclusions():
    _, excluded = v2.frozen(PREVIOUS)
    if (
        v2.verify(PREVIOUS)
        != read(v2.LOCK.parent / "candidate-receipt.json")["collection"]
    ):
        raise ValueError("changed second sample")
    rows = map(
        json.loads, (PREVIOUS / "private.jsonl").read_text(encoding="utf8").splitlines()
    )
    for row in rows:
        excluded["ids"].extend([row["id"], digest([row["run"], row["id"]])[:24]])
        excluded["questions"].append(digest(row["trace"]["request"]))
        excluded["inputs"].append(digest(row["trace"]["state"]["input"]))
    for t, _ in challenge.cases():
        excluded["questions"].append(digest(t["request"]))
    return excluded


def freeze(folder):
    if replay.run() != read(replay.REPORT):
        raise ValueError("development replay changed")
    plan = source()
    excluded = exclusions()
    v1.validate_split(plan, excluded)
    if LOCK.exists():
        raise FileExistsError(LOCK)
    folder.mkdir(parents=True, exist_ok=False)
    nat.write(folder / "protocol.json", plan)
    nat.write(folder / "excluded.json", excluded)
    nat.write(
        LOCK,
        {
            "at": datetime.now(UTC).isoformat(),
            "protocol": digest(plan),
            "exclusions": digest(excluded),
            "groups": len(plan["tasks"]),
            "attempts": 48,
            "ollama": read(PREVIOUS / "started.json")["ollama"],
            "python": platform.python_version(),
            "node": subprocess.check_output(["node", "-v"], text=True).strip(),
            "settings": {k: v for k, v in plan.items() if k != "tasks"},
        },
    )


def frozen(folder):
    plan = source()
    excluded = read(folder / "excluded.json")
    lock = read(LOCK)
    if (
        read(folder / "protocol.json") != plan
        or digest(plan) != lock["protocol"]
        or digest(excluded) != lock["exclusions"]
        or lock["settings"] != {k: v for k, v in plan.items() if k != "tasks"}
    ):
        raise ValueError("changed candidate")
    v1.validate_split(plan, excluded)
    return plan, excluded


def manifest(folder, rows, plan):
    return {
        **decisions.manifest(folder, rows, plan),
        "candidate": nat.fingerprint(LOCK),
        "review_by_run": digest(review_copy(rows, plan).decode()),
        "distinct_traces": len({r["id"] for r in rows}),
        "statuses": dict(Counter(r["trace"]["retry"]["status"] for r in rows)),
        "adapters": dict(Counter(r["adapter"] for r in rows)),
    }


def verify(folder):
    plan, excluded = frozen(folder)
    start = read(folder / "started.json")
    lock = read(LOCK)
    if start["at"] <= lock["at"] or start["ollama"] != lock["ollama"]:
        raise ValueError("invalid collection start")
    if read(folder / "started.json")["protocol"] != digest(plan):
        raise ValueError("changed start record")
    rows = [
        json.loads(s)
        for s in (folder / "private.jsonl").read_text(encoding="utf8").splitlines()
    ]
    if read(folder / "manifest.json") != manifest(folder, rows, plan):
        raise ValueError("changed collection")
    ids = {r["id"] for r in rows}
    if (
        len(rows) != 48
        or ids.intersection(excluded["ids"])
        or len({r["run"] for r in rows}) != 48
    ):
        raise ValueError("invalid review IDs or runs")
    for (task, v), r in zip(schedule(plan), rows, strict=True):
        t = r["trace"]
        if (
            r["variant"] != v
            or r["group"] != task["group"]
            or r["adapter"] != task["adapter"]
            or t["request"] != task["request"]
            or review_id(t) != r["id"]
        ):
            raise ValueError("changed binding")
        if t["state"] is not None:
            state = t["state"]
            data = state["observed"]
            if task["component"] in ("lead", "routing"):
                if state["component"] != task["component"]:
                    raise ValueError("changed component")
                view = decisions.public_result(task, data)
            else:
                view = nat.public_result(task["adapter"], data)
            if state["input"] != task["input"] or t["audit"] != {"tool_response": view}:
                raise ValueError("changed observation")
        complete = t["retry"]["status"] == "complete"
        if complete and (
            not t["state"] or not t["reply"] or t["reply"] != nat.redact(r["raw_reply"])
        ):
            raise ValueError("invalid reply")
        if not complete and t["reply"] is not None:
            raise ValueError("failed attempt exposed")
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "review.csv"
        worksheet(copy, rows)
        if copy.read_bytes() != (folder / "review.csv").read_bytes():
            raise ValueError("changed blinded worksheet")
    if review_copy(rows, plan) != (folder / "review-by-run.csv").read_bytes():
        raise ValueError("changed review IDs")
    return manifest(folder, rows, plan)


def collect(folder):
    plan, _ = frozen(folder)
    lock = read(LOCK)
    roots = {a: Path(".agentwatch", a).resolve() for a in plan["pins"]}
    if not all(workflows.verified(roots[a], pin) for a, pin in plan["pins"].items()):
        raise ValueError("unverified application")
    if (
        platform.python_version() != lock["python"]
        or subprocess.check_output(["node", "-v"], text=True).strip() != lock["node"]
    ):
        raise ValueError("runtime changed")
    if (folder / "started.json").exists():
        raise FileExistsError("already started")
    rows = []
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        nat.check_model(client, nat.TARGET, nat.REVISION)
        nat.check_model(client, evaluator.MODEL, evaluator.REVISION)
        if (
            client.get("/api/version").raise_for_status().json()["version"]
            != lock["ollama"]
        ):
            raise ValueError("model server changed")
        nat.write(
            folder / "started.json",
            {
                "at": datetime.now(UTC).isoformat(),
                "protocol": digest(plan),
                "ollama": client.get("/api/version")
                .raise_for_status()
                .json()["version"],
            },
        )
        with (folder / "private.jsonl").open("x", encoding="utf8") as stream:
            for task, v in schedule(plan):
                attempt = (
                    decisions.attempt
                    if task["component"] in ("lead", "routing")
                    else nat.attempt
                )
                r = attempt(task, v, client, roots[task["adapter"]])
                stream.write(json.dumps(r) + "\n")
                stream.flush()
                rows.append(r)
                print(len(rows), r["trace"]["retry"]["status"], flush=True)
    worksheet(folder / "review.csv", rows)
    with (folder / "review-by-run.csv").open("xb") as f:
        f.write(review_copy(rows, plan))
    nat.write(folder / "manifest.json", manifest(folder, rows, plan))
    verify(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "collect", "verify"])
    parser.set_defaults(folder=FOLDER)
    args = parser.parse_args()
    if args.action == "freeze":
        freeze(args.folder)
    elif args.action == "collect":
        collect(args.folder)
    else:
        print(verify(args.folder))
