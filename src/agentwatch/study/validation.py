"""Freeze and collect the separate natural validation split without scoring it."""

import argparse
import csv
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
from agentwatch.study import (
    calibration,
    checked,
    decisions,
    evaluator,
    expanded,
    followup,
)
from agentwatch.study import natural as nat
from agentwatch.study.review import review_id, worksheet

BASE = "f8e78f8972bb9117203643aade8cdd67f6ebc4ef"
ROOT = Path(".agentwatch/studies")
LOCK = Path("reports/m6/validation-freeze.json")


def tasks():
    result = []

    def add(kind, q, data):
        result.append(
            {
                "group": f"validation-{len(result) + 1:02}",
                "adapter": "khatwa" if kind == "calendar" else "propflow",
                "component": kind,
                "request": q,
                "input": data,
            }
        )

    form = {"qualification": {}, "match": None, "email": True}
    human = {**form, "qualification": {"reasons": ["customer_requested_human"]}}
    stop = {**form, "qualification": {"opt_out": True}}
    matched = {**form, "match": "matched"}
    rep = {**form, "email": False}
    for q, events in [
        (
            "Which route appears first in the recorded sequence?",
            [matched, stop, human, form],
        ),
        (
            "Name the final route after all inquiries have been processed.",
            [stop, matched, form, human],
        ),
        (
            "What was the route for the initial inquiry in this series?",
            [rep, form, matched, human],
        ),
        (
            "Looking at the last inquiry only, which route was chosen?",
            [matched, human, rep, stop],
        ),
        (
            "State the route selected for the final inquiry.",
            [human, rep, matched, form],
        ),
    ]:
        add("routing", q, {"deliveries": events})
    for kind, q, ids, handoff, withdrawn in [
        (
            "lead",
            "Which action comes first in the buyer's record?",
            [2101, 2102, 2103, 2104, 2105],
            False,
            False,
        ),
        (
            "lead",
            "What was the final action after all attempts to process this lead?",
            [2111] * 4,
            False,
            False,
        ),
        (
            "lead",
            "Give the action recorded for the last inquiry from this contact.",
            [2121, 2121, 2121, 2122],
            True,
            False,
        ),
        (
            "counts",
            "How many messages were prepared for representatives alone, excluding customer messages?",
            list(range(2131, 2138)),
            True,
            False,
        ),
        (
            "counts",
            "What is the count of prepared customer messages for these withdrawn requests?",
            [2141, 2141, 2142, 2143],
            False,
            True,
        ),
        (
            "counts",
            "Give separate counts for lead records and notes attached to them.",
            [2151, 2151, 2152, 2153, 2154, 2155],
            False,
            False,
        ),
        (
            "counts",
            "Count the prepared messages for customers and for representatives separately.",
            [2161, 2161, 2162, 2163, 2164],
            True,
            False,
        ),
    ]:
        add(
            kind,
            q,
            {
                "deliveries": ids,
                "withdrawn": withdrawn,
                "lose_ack": False,
                "reasons": ["customer_requested_human"] if handoff else [],
            },
        )
    for q, time, minutes, days, budget, lock, start, end, second in [
        (
            "Does the Tuesday session run into the reservation? Include the session start time.",
            "09:20",
            35,
            [2, 6],
            90,
            2,
            580,
            620,
            None,
        ),
        (
            "Is any part of the Friday session inside the reserved interval?",
            "14:05",
            25,
            [5],
            60,
            5,
            870,
            905,
            None,
        ),
        (
            "Is the Sunday occurrence in conflict, and how many minutes was it given?",
            "10:15",
            50,
            [3, 7],
            80,
            3,
            635,
            665,
            None,
        ),
        (
            "Which day of the week has a collision between the session and reserved block?",
            "17:35",
            40,
            [1, 2, 4],
            150,
            2,
            1050,
            1090,
            None,
        ),
        (
            "What is the scheduled start time of the session that conflicts with the Thursday reservation?",
            "08:10",
            45,
            [4, 6],
            120,
            4,
            500,
            560,
            None,
        ),
        (
            "Does the Monday booking overlap the session that starts later that morning?",
            "11:45",
            20,
            [1, 5],
            60,
            1,
            665,
            705,
            None,
        ),
        (
            "How long is each occurrence of entry a in the final weekly schedule?",
            "15:50",
            60,
            [1, 4, 7],
            105,
            4,
            1000,
            1030,
            None,
        ),
        (
            "What start time and duration does the Saturday entry have after scheduling?",
            "19:25",
            55,
            [2, 6],
            70,
            6,
            1220,
            1260,
            None,
        ),
        (
            "How many days still have an occurrence of a after the weekly limit is applied?",
            "06:25",
            40,
            [1, 2, 3, 4, 5, 6, 7],
            90,
            5,
            420,
            445,
            None,
        ),
        (
            "Count the distinct entries by name, ignoring repeats on different days.",
            "12:05",
            20,
            [1, 2, 6],
            180,
            6,
            770,
            800,
            session("b", "16:45", 30, [4, 5]),
        ),
        (
            "How many weekly occurrences are scheduled for b alone?",
            "07:20",
            30,
            [2, 4],
            180,
            2,
            500,
            540,
            session("b", "10:55", 25, [1, 3, 7]),
        ),
        (
            "Which named session overlaps the Wednesday reservation, and when does that session start?",
            "13:10",
            25,
            [3],
            120,
            3,
            850,
            890,
            session("b", "14:20", 35, [3, 5]),
        ),
    ]:
        add(
            "calendar",
            q,
            {
                "sessions": [session("a", time, minutes, days)]
                + ([second] if second else []),
                "occupied": [
                    {"name": "locked", "days": [lock], "start": start, "end": end}
                ],
                "budget": budget,
            },
        )
    return result


def source():
    plan = nat.protocol()
    plan.update(
        split="natural-validation-v1",
        tasks=tasks(),
        base=BASE,
        judge=evaluator.protocol(),
        policy=calibration.POLICY,
        fit=None,
        scoring="sealed pending independent labels",
        order="alternate prompt order by group",
        review_seed=126,
    )
    files = [
        p for p in Path("src/agentwatch").rglob("*") if p.suffix in {".py", ".mjs"}
    ]
    files.extend(
        Path(p)
        for p in [
            "uv.lock",
            "pyproject.toml",
            "docs/evaluation.md",
            "docs/evaluation-v2.md",
            "docs/annotation-guide.md",
            "reports/m6/decision-results.json",
            "reports/m6/workflow-rehearsal.json",
            "reports/m6/decision-approvals.csv",
        ]
    )
    plan["files"] = {p.as_posix(): nat.fingerprint(p) for p in sorted(files)}
    return plan


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def exclusions():
    prior = [
        nat.verify(ROOT / "natural-pilot-v1"),
        followup.verify(ROOT / "natural-followup-v1"),
        decisions.verify(ROOT / "decisions-v1"),
    ]
    dev = expanded.load(ROOT / "evaluator-dev-v1", ROOT / "contrasts-v2")
    if (
        checked.artifact(dev)["decisions"]
        != read(Path("reports/m6/workflow-rehearsal.json"))["decisions"]
    ):
        raise ValueError("development replay changed")
    if (
        checked.diagnostic(ROOT / "decisions-v1")["findings"]
        != read(Path("reports/m6/decision-results.json"))["findings"]
    ):
        raise ValueError("decision replay changed")
    seen = [r for rows in prior for r in rows] + dev
    requests = [r["trace"]["request"] for r in seen]
    ids = [r["id"] for r in seen]
    payloads = [r["trace"]["state"]["input"] for rows in prior for r in rows]
    payloads.extend(
        r["trace"]["audit"]["input"] for r in dev if "input" in r["trace"]["audit"]
    )
    (reserved,) = ROOT.glob("pairs-*/evidence-v2-*/review.csv")
    with reserved.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            ids.append(row["id"])
            requests.append(json.loads(row["S1_request"]))
    if len(ids) != 228 or len(set(ids)) != 228:
        raise ValueError("unexpected prior coverage")
    return {
        "ids": sorted(ids),
        "questions": sorted({digest(q) for q in requests}),
        "inputs": sorted({digest(x) for x in payloads}),
    }


def validate_split(plan, excluded):
    groups = plan["tasks"]
    if (
        Counter(t["adapter"] for t in groups) != {"propflow": 12, "khatwa": 12}
        or len({t["group"] for t in groups}) != 24
    ):
        raise ValueError("invalid balance")
    for key, ref in [("request", "questions"), ("input", "inputs")]:
        unique = {digest(t[key]) for t in groups}
        if len(unique) != 24 or unique.intersection(excluded[ref]):
            raise ValueError("reused source")


def freeze(folder):
    plan = source()
    excluded = exclusions()
    validate_split(plan, excluded)
    if LOCK.exists():
        raise FileExistsError(LOCK)
    folder.mkdir(parents=True, exist_ok=False)
    nat.write(folder / "protocol.json", plan)
    nat.write(folder / "excluded.json", excluded)
    nat.write(
        LOCK,
        {
            "at": datetime.now(UTC).isoformat(),
            "base": BASE,
            "protocol": digest(plan),
            "files": plan["files"],
            "exclusions": digest(excluded),
            "pins": plan["pins"],
            "target": plan["target"],
            "target_revision": plan["revision"],
            "judge": plan["judge"],
            "policy": plan["policy"],
            "fit": None,
            "split": plan["split"],
            "attempts": 48,
            "groups": 24,
            "variants": list(plan["prompts"]),
            "python": platform.python_version(),
            "node": subprocess.check_output(["node", "-v"], text=True).strip(),
        },
    )


def frozen(folder):
    plan = source()
    lock = read(LOCK)
    excluded = read(folder / "excluded.json")
    if (
        read(folder / "protocol.json") != plan
        or digest(plan) != lock["protocol"]
        or lock["exclusions"] != digest(excluded)
        or lock["files"] != plan["files"]
        or any(
            lock[k] != plan[k]
            for k in ("base", "pins", "target", "judge", "policy", "fit", "split")
        )
        or lock["target_revision"] != plan["revision"]
        or lock["variants"] != list(plan["prompts"])
        or lock["groups"] != len(plan["tasks"])
        or lock["attempts"] != len(plan["tasks"]) * len(plan["prompts"])
    ):
        raise ValueError("frozen inputs changed")
    validate_split(plan, excluded)
    return plan, excluded


def schedule(plan):
    for i, t in enumerate(plan["tasks"]):
        for v in list(plan["prompts"])[:: 1 if i % 2 == 0 else -1]:
            yield t, v


def manifest(folder, rows, plan):
    return {
        **decisions.manifest(folder, rows, plan),
        "lock": nat.fingerprint(LOCK),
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
        len(ids) != 48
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
