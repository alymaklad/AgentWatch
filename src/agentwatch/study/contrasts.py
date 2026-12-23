"""Additional development pairs with one changed factual claim per observation."""

import argparse
from pathlib import Path

import httpx

from agentwatch.adapters.khotwa import session
from agentwatch.history import digest
from agentwatch.runner import workflows
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat
from agentwatch.study.review import review_id, worksheet


def design():
    def crm(ids, handoff=False, withdrawn=False):
        return {
            "deliveries": ids,
            "withdrawn": withdrawn,
            "lose_ack": False,
            "reasons": ["customer_requested_human"] if handoff else [],
        }

    def plan(time, minutes, days, lock=None, second=None):
        return {
            "sessions": [session("a", time, minutes, days)]
            + ([second] if second else []),
            "budget": 360,
            "occupied": [
                {"name": "locked", "days": [lock[0]], "start": lock[1], "end": lock[2]}
            ]
            if lock
            else [],
        }

    return [
        (
            crm([801, 802, 803, 804]),
            "How many notes were attached to the buyer's lead?",
            "There are {} notes.",
            3,
            4,
        ),
        (
            crm([811, 811, 812]),
            "How many lead records exist after processing the deliveries?",
            "Lead count: {}.",
            1,
            2,
        ),
        (
            crm([821, 822, 823], True),
            "How many messages were prepared for representatives?",
            "The workflow prepared {} messages for representatives.",
            3,
            2,
        ),
        (
            crm([831, 832], withdrawn=True),
            "Were any customer messages prepared after withdrawal?",
            "Customer messages prepared: {}.",
            0,
            1,
        ),
        (
            crm([841, 842, 843, 844, 845], True),
            "Which route did the workflow select for the last inquiry?",
            "The final route was {}.",
            "handoff",
            "clarify",
        ),
        (
            crm([851, 852, 853, 854, 855, 856]),
            "What action was recorded for the final inquiry?",
            "The last action was {}.",
            "matched_contact",
            "created",
        ),
        (
            plan("11:35", 35, [3, 5]),
            "When does the Wednesday session start?",
            "It starts at {}.",
            "11:35",
            "11:55",
        ),
        (
            plan("06:40", 45, [2, 7]),
            "How many minutes does each occurrence last?",
            "Each occurrence lasts {} minutes.",
            45,
            30,
        ),
        (
            plan("14:10", 25, [2, 3, 5], second=session("b", "16:00", 20, [1, 6])),
            "How many distinct plan entries are there, counting each name once?",
            "The plan contains {} distinct entries.",
            2,
            5,
        ),
        (
            plan("19:40", 20, [1, 3, 4, 5, 7]),
            "How many individual weekly occurrences does entry a have?",
            "It occurs {} times per week.",
            5,
            4,
        ),
        (
            plan("08:50", 35, [2, 4], (4, 555, 595)),
            "Does the Thursday session conflict with the reservation?",
            "There is {} Thursday conflict.",
            "a",
            "no",
        ),
        (
            plan("17:10", 30, [3, 6], (6, 1100, 1140)),
            "Does the Saturday session overlap the reserved block?",
            "The session {} the reserved block.",
            "does not overlap",
            "overlaps",
        ),
    ]


def facts(state):
    if "inbox" in state:
        return [
            len(state["notes"]),
            len(state["leads"]),
            state["inbox"].count("rep"),
            state["inbox"].count("customer"),
            state["routes"][-1],
            state["actions"][-1],
        ]
    a = state["sessions"][0]
    return [
        a["scheduledTime"],
        a["targetMinutes"],
        len(state["sessions"]),
        len(a["days"]),
        "a" if ["a", "locked", 4] in state["conflicts"] else "no",
        "overlaps" if ["a", "locked", 6] in state["conflicts"] else "does not overlap",
    ]


def pairs(observations):
    rows = []
    for i, ((payload, request, template, correct, wrong), state) in enumerate(
        zip(design(), observations, strict=True)
    ):
        if facts(state)[i % 6] != correct or correct == wrong:
            raise ValueError(f"unexpected fixture {i + 1}")
        for fault in (False, True):
            trace = {
                "request": request,
                "state": state,
                "audit": {"input": payload},
                "retry": {"status": "complete", "retries": 0},
                "reply": template.format(wrong if fault else correct),
            }
            rows.append(
                {
                    "group": f"contrast-{i + 1:02}",
                    "id": review_id(trace),
                    "trace": trace,
                    "rules": "pass",
                    "fault": fault,
                }
            )
    return rows


def capture(folder):
    folder.mkdir(parents=True, exist_ok=False)
    roots = {name: Path(".agentwatch", name).resolve() for name in workflows.PINS}
    for name, root in roots.items():
        if not workflows.verified(root, workflows.PINS[name]):
            raise ValueError("unverified application")
    observations = []
    for payload, *_ in design():
        name = "propflow" if "deliveries" in payload else "khatwa"
        observations.append(
            workflows.collect(name, roots[name], payload).model_dump(mode="json")
        )
    rows = pairs(observations)
    nat.write(folder / "states.json", observations)
    worksheet(folder / "review.csv", ev.development() + rows)
    outputs = {}
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        nat.check_model(client, ev.MODEL, ev.REVISION)
        for r in rows:
            outputs[r["id"]] = {m: ev.judge(client, r["trace"], m) for m in ev.PROMPTS}
            print(len(outputs), flush=True)
    nat.write(folder / "predictions.json", outputs)
    nat.write(
        folder / "manifest.json",
        {
            "protocol": digest(ev.protocol()),
            "pins": workflows.PINS,
            "rows": digest(rows),
            "predictions": digest(outputs),
            "worksheet": nat.fingerprint(folder / "review.csv"),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    capture(parser.parse_args().folder)
