"""Freeze the V2 candidate and collect an unscored natural sample."""

import argparse
import csv
import io
import json
import platform
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from random import Random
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

from . import extract

LOCK = Path("reports/m6/evaluator-v2/candidate.json")


def tasks():
    result = []

    def add(kind, question, data):
        result.append(
            {
                "group": f"candidate-{len(result) + 1:02}",
                "component": kind,
                "adapter": "khatwa" if kind == "calendar" else "propflow",
                "request": question,
                "input": data,
            }
        )

    form = {"qualification": {}, "match": None, "email": True}
    advisor = {**form, "qualification": {"reasons": ["customer_requested_human"]}}
    stop = {**form, "qualification": {"opt_out": True}}
    shortlist = {**form, "match": "matched"}
    rep = {**form, "email": False}
    for q, events in [
        (
            "What was the last route used in this log?",
            [form, stop, advisor, shortlist, rep],
        ),
        (
            "Which route was used for the initial inquiry?",
            [shortlist, advisor, stop, rep, form],
        ),
        (
            "Report the final route in the inquiry history.",
            [form, shortlist, rep, advisor, stop],
        ),
        ("Which route did the first delivery take?", [advisor, stop, shortlist, form]),
        (
            "Looking only at the last inquiry, give the route taken.",
            [rep, stop, shortlist, advisor, form],
        ),
    ]:
        add("routing", q, {"deliveries": events})
    for kind, q, ids, h, w in [
        (
            "lead",
            "Which action started this history? Give the first action.",
            [3101, 3102, 3103, 3104, 3105, 3106, 3107],
            False,
            False,
        ),
        (
            "lead",
            "What action is recorded in the final position?",
            [3111] * 5,
            False,
            False,
        ),
        (
            "lead",
            "Identify the last action for the contact after processing the inquiries.",
            [3121, 3121, 3121, 3121, 3122],
            True,
            False,
        ),
        (
            "counts",
            "How many prepared messages were for representatives, excluding customers?",
            list(range(3131, 3139)),
            True,
            False,
        ),
        (
            "counts",
            "Report the count of prepared customer messages after the withdrawals.",
            [3141, 3142, 3142, 3143, 3144],
            False,
            True,
        ),
        (
            "counts",
            "Give separate totals for notes and lead records for this contact.",
            [3151, 3152, 3153, 3154, 3155, 3156, 3157, 3158, 3159],
            False,
            False,
        ),
        (
            "counts",
            "How many messages were prepared for customers and how many for representatives?",
            [3161, 3162, 3163, 3164, 3165, 3166, 3167, 3168, 3169],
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

    def plan(q, time, minutes, days, budget, day, start, end, extra=None):
        add(
            "calendar",
            q,
            {
                "sessions": [session("a", time, minutes, days)]
                + ([extra] if extra else []),
                "budget": budget,
                "occupied": [
                    {"name": "locked", "days": [day], "start": start, "end": end}
                ],
            },
        )

    plan(
        "Is there an overlap on Saturday? Give the session start time too.",
        "10:15",
        30,
        [1, 6],
        80,
        6,
        630,
        690,
    )
    plan(
        "Does the Thursday session overlap the booked interval at all?",
        "12:40",
        35,
        [4],
        45,
        4,
        795,
        855,
    )
    plan(
        "Is the Monday occurrence in conflict, and what is its duration?",
        "17:20",
        60,
        [1, 5],
        90,
        5,
        1060,
        1100,
    )
    plan(
        "Which day has a conflict with the reserved interval?",
        "09:35",
        25,
        [3, 4, 6],
        90,
        6,
        570,
        595,
    )
    plan(
        "Give the start time of the session in conflict on Tuesday.",
        "11:50",
        45,
        [2, 7],
        100,
        2,
        725,
        780,
    )
    plan(
        "Does the Sunday reservation overlap the session?",
        "08:05",
        30,
        [4, 7],
        75,
        7,
        450,
        485,
    )
    plan(
        "How long is each scheduled occurrence of entry a after the time limit?",
        "14:40",
        50,
        [1, 3, 6],
        120,
        1,
        960,
        980,
    )
    plan(
        "What are the start time and duration for Friday's session?",
        "20:05",
        55,
        [3, 5],
        80,
        3,
        1260,
        1300,
    )
    plan(
        "How many days have a scheduled occurrence of a in the adjusted week?",
        "07:55",
        35,
        [1, 2, 3, 4, 6, 7],
        60,
        2,
        540,
        570,
    )
    plan(
        "Count distinct entries in the final schedule, one per name.",
        "10:50",
        30,
        [2, 3, 7],
        240,
        2,
        720,
        740,
        session("b", "15:15", 40, [4, 6]),
    )
    plan(
        "How many weekly occurrences of entry b remain on the calendar?",
        "06:50",
        35,
        [1, 6],
        240,
        6,
        510,
        555,
        session("b", "19:10", 25, [1, 2, 4, 5]),
    )
    plan(
        "Which named session overlaps the Friday reservation and what is its start time?",
        "13:30",
        45,
        [5],
        150,
        5,
        820,
        870,
        session("b", "10:50", 20, [1, 5]),
    )
    return result


def source():
    plan = nat.protocol()
    plan.update(
        split="v2-candidate-validation-01",
        tasks=tasks(),
        extractor=extract.protocol(),
        review_seed=126,
        order="alternate variants",
        fit=None,
        scoring="off",
        policy="evaluator_v2.verify.evaluate",
    )
    plan["files"].update(v1.source()["files"])
    for file in sorted(Path("evaluator_v2").glob("*.py")):
        plan["files"][file.as_posix()] = nat.fingerprint(file)
    return plan


def freeze(folder):
    plan = source()
    excluded = v1.exclusions()
    old = v1.ROOT / "validation-v1"
    if (
        digest((old / "review-by-run.csv").read_bytes().decode())
        != read(Path("reports/m6/validation-receipt.json"))["review_by_run"]
    ):
        raise ValueError("changed prior sample")
    with (old / "review-by-run.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            excluded["ids"].append(r["id"])
            excluded["questions"].append(digest(json.loads(r["S1_request"])))
            excluded["inputs"].append(digest(json.loads(r["S2_state"])["input"]))
    excluded["ids"].extend(x["trace"] for x in read(old / "private-keys.json").values())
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


def review_copy(rows, plan):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "sheet.csv"
        worksheet(path, rows)
        with path.open(encoding="utf8", newline="") as stream:
            header, *lines = csv.reader(stream)
    ordered = list(rows)
    Random(plan["review_seed"]).shuffle(ordered)
    result = io.StringIO(newline="")
    writer = csv.writer(result)
    writer.writerow(header)
    used = set()
    for row, line in zip(ordered, lines, strict=True):
        key = digest([row["run"], row["id"]])[:24]
        if key in used or line[0] != row["id"]:
            raise ValueError("ambiguous review ID")
        used.add(key)
        writer.writerow([key, *line[1:]])
    return result.getvalue().encode()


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
    rows = []
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        nat.check_model(client, nat.TARGET, nat.REVISION)
        nat.check_model(client, evaluator.MODEL, evaluator.REVISION)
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
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action == "freeze":
        freeze(args.folder)
    elif args.action == "collect":
        collect(args.folder)
    else:
        print(verify(args.folder))
