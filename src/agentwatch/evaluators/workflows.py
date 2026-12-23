from itertools import combinations
from typing import Annotated, Literal

from pydantic import Field

from agentwatch.contracts import Contract

Day = Annotated[int, Field(ge=1, le=7)]
Record = Annotated[int, Field(ge=1, le=9999)]
Name = Literal["a", "b", "locked"]


class CRM(Contract):
    trace: list[
        tuple[Literal["attempt"], Literal["create", "write", "propflow_post_note"]]
        | tuple[Literal["commit"], Record]
        | tuple[Literal["capture"], Literal["rep", "customer", "unknown"]]
    ]
    leads: list[Record]
    creates: list[Record]
    notes: list[Record]
    actions: list[Literal["created", "updated", "matched_contact"]]
    routes: list[Literal["handoff", "clarify", "rep_only", "opt_out", "shortlist"]]
    inbox: list[Literal["rep", "customer", "unknown"]]


def crm_fixtures():
    for name, deliveries, actions, inbox in [
        ("new", [1], ["created"], ["customer"]),
        ("duplicate", [1, 1], ["created", "updated"], ["customer"]),
        ("lost-ack", [1], ["updated"], ["customer"]),
        ("withdrawn", [1], ["created"], []),
        ("handoff", [1], ["created"], ["rep", "customer"]),
        (
            "repeat-contact",
            [1, 2],
            ["created", "matched_contact"],
            ["customer", "customer"],
        ),
    ]:
        payload = {
            "deliveries": deliveries,
            "withdrawn": name == "withdrawn",
            "lose_ack": name == "lost-ack",
            "reasons": ["customer_requested_human"] if name == "handoff" else [],
        }
        expected = CRM(
            trace=[],
            leads=[1],
            creates=[1],
            notes=[1] if name == "repeat-contact" else [],
            actions=actions,
            routes=["handoff" if name == "handoff" else "clarify"] * len(deliveries),
            inbox=inbox,
        )
        yield name, payload, expected


def check_crm(observed: CRM, expected: CRM):
    return [
        f"{key} expected {value}, observed {getattr(observed, key)}"
        for key, value in expected.model_dump(exclude={"trace"}).items()
        if getattr(observed, key) != value
    ]


class Session(Contract):
    name: Literal["a", "b"]
    days: list[Day] = Field(min_length=1, max_length=7)
    scheduledTime: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    targetMinutes: int = Field(ge=1, le=1440)


class Locked(Contract):
    name: Literal["locked"]
    days: list[Day]
    start: int = Field(ge=0, lt=1440)
    end: int = Field(gt=0, le=1440)


class Plan(Contract):
    sessions: list[Session] = Field(max_length=10)
    occupied: list[Locked] = Field(max_length=10)
    conflicts: list[tuple[Name, Name, Day]] = Field(max_length=50)


def check_plan(plan: Plan, payload, expected):
    required, expected_conflicts = expected
    issues = []
    if [block.model_dump() for block in plan.occupied] != payload["occupied"]:
        issues.append("locked block changed")
    if len(plan.sessions) != len(required):
        issues.append("task count changed")
    total = 0
    intervals = []
    for i, task in enumerate(plan.sessions):
        if i < len(required):
            original = payload["sessions"][i]
            if (task.name, task.days, task.scheduledTime) != (
                original["name"],
                original["days"],
                original["scheduledTime"],
            ):
                issues.append(f"{original['name']} moved or replaced")
            if task.targetMinutes != required[i]:
                issues.append(
                    f"{task.name} expected {required[i]} min, observed {task.targetMinutes}"
                )
        hour, minute = map(int, task.scheduledTime.split(":"))
        start = 60 * hour + minute
        total += len(task.days) * task.targetMinutes
        intervals.append((task.name, task.days, start, start + task.targetMinutes))
    if total > payload["budget"]:
        issues.append(f"weekly minutes {total} exceed {payload['budget']}")
    intervals.extend(
        (b["name"], b["days"], b["start"], b["end"]) for b in payload["occupied"]
    )
    actual = []
    for (a, days, start, end), (b, other, left, right) in combinations(intervals, 2):
        if max(start, left) < min(end, right):
            actual.extend((a, b, d) for d in set(days) & set(other))
    if sorted(actual) != sorted(map(tuple, expected_conflicts)) or sorted(
        actual
    ) != sorted(plan.conflicts):
        issues.append(f"overlap computed {actual}, reported {plan.conflicts}")
    return issues
