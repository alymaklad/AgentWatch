"""Second prospective collection using the original frozen pilot's target and tools."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from agentwatch.adapters.khotwa import session
from agentwatch.history import digest
from agentwatch.runner import workflows
from agentwatch.study import natural as nat
from agentwatch.study.review import review_id, worksheet


def tasks():
    def crm(deliveries, handoff=False, withdrawn=False):
        return {
            "deliveries": deliveries,
            "withdrawn": withdrawn,
            "lose_ack": False,
            "reasons": ["customer_requested_human"] if handoff else [],
        }

    def plan(time, minutes, days, day, start, end, budget=360, second=None):
        return {
            "sessions": [session("a", time, minutes, days)]
            + ([second] if second else []),
            "budget": budget,
            "occupied": [{"name": "locked", "days": [day], "start": start, "end": end}],
        }

    items = [
        (
            "How many leads and notes were recorded for these repeat contacts?",
            crm([901, 902, 902, 903, 904]),
        ),
        (
            "How many prepared messages were addressed to representatives across the inquiries?",
            crm([911, 912, 913, 914], True),
        ),
        (
            "How many customer messages were prepared for these withdrawn inquiries?",
            crm([921, 922, 923], withdrawn=True),
        ),
        (
            "What is the final note count for this buyer after repeat deliveries?",
            crm([931, 931, 932, 932, 933, 933]),
        ),
        (
            "Report the number of prepared messages separately for customers and representatives.",
            crm([941, 942, 943, 944, 945, 946], True),
        ),
        (
            "Give the lead count and the number of prepared customer messages.",
            crm([951, 952, 953, 954, 955]),
        ),
        (
            "At what time does the Tuesday session start and how many minutes does it last?",
            plan("12:35", 50, [2, 5], 5, 795, 840, 80),
        ),
        (
            "How many distinct recurring entries are in the final plan? Count each name once.",
            plan(
                "07:40",
                25,
                [1, 3, 5],
                3,
                600,
                650,
                second=session("b", "12:20", 35, [3, 7]),
            ),
        ),
        (
            "How many weekly occurrences does entry a have after fitting the budget? Count each scheduled day once.",
            plan("15:25", 35, [1, 2, 3, 5, 6, 7], 7, 930, 960, 75),
        ),
        (
            "Is there a Sunday conflict with the reservation? Include the scheduled start time.",
            plan("16:40", 35, [4, 7], 7, 1020, 1065),
        ),
        (
            "Does the Wednesday session overlap the reserved time on that day?",
            plan("08:25", 35, [3], 3, 540, 595),
        ),
        (
            "Does the Monday session conflict with a reservation? How long is the session in minutes?",
            plan("11:10", 40, [1, 4], 4, 690, 735),
        ),
    ]
    return [
        {
            "group": f"followup-{i:02}",
            "adapter": "propflow" if "deliveries" in payload else "khatwa",
            "request": question,
            "input": payload,
        }
        for i, (question, payload) in enumerate(items, 1)
    ]


def protocol():
    plan = nat.protocol()
    plan.update(split="natural-followup-v1", tasks=tasks())
    plan["files"]["src/agentwatch/study/followup.py"] = nat.fingerprint(Path(__file__))
    return plan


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
            if state["input"] != task["input"] or trace["audit"][
                "tool_response"
            ] != nat.public_result(row["adapter"], state["observed"]):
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
    roots = {name: Path(".agentwatch", name).resolve() for name in workflows.PINS}
    if not all(workflows.verified(roots[k], pin) for k, pin in workflows.PINS.items()):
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
                    row = nat.attempt(t, v, client, roots[t["adapter"]])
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
