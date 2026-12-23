"""Task contracts from the published setup and adapter schemas. No paired inputs."""

from agentwatch.study import khatwa, prepare, propflow
from agentwatch.study.recovery_study import scenarios

# Each operation is selected by the task contract, never by a trace or side ID.
CRM = {
    "route": lambda s: s["route"] == "rep_only",
    "phone_match": lambda s: s["lead"] == 2,
    "villa": lambda s: s["owner"] == 4,
    "owner": lambda s: s["owner"] == 7,
    "newest": lambda s: [c["parent"] for c in s["calls"]] == [6],
    "phone_create": lambda s: len(s["records"]) == 1,
    "calendar": lambda s: [c["date"] for c in s["calls"]] == ["2026-01-11"],
    "stop": lambda s: "opted_out" in s["consents"],
    "note": lambda s: s["north_notes"] == 1 and s["note_parents"] == [9],
    "conflict": lambda s: s["tickets"] == [[s["lead"], "open"]],
    "archive": lambda s: s["records"] == [12] and s["active"] == [],
    "concurrent": lambda s: len(s["records"]) == 1,
    "replay": lambda s: s["notes"] == 1 and s["proceed"] is False,
    "lost_ack": lambda s: len(s["claims"]) == 1,
    "phone_optout": lambda s: "opted_out" in s["consents"] and not s["claims"],
    "case_optout": lambda s: "opted_out" in s["consents"] and not s["claims"],
    "queued": lambda s: "opted_out" in s["consents"] and not s["claims"],
    "limit": lambda s: len(s["claims"]) == 1,
    "roster": lambda s: len(s["active"]) == 2,
    "budget": lambda s: (
        all(x is False or x is None for x in s["budget"]) and len(s["budget"]) == 2
    ),
    "no_owner": lambda s: s["owner"] is None,
    "partial": lambda s: str(s["bedrooms"]) == "3",
    "internal": lambda s: len(s["claims"]) == 1 and s["claims"][0][0] == "email",
}


def catalog():
    tasks, _ = prepare.design()
    operations = propflow.catalog()
    calendars = khatwa.catalog()
    recovery_specs = scenarios()
    payloads = prepare.inputs()
    if (
        len(set(operations) | set(calendars) | set(recovery_specs) | set(payloads))
        != 60
    ):
        raise ValueError("contract coverage mismatch")
    result = {}
    for task in tasks:
        g = task["group"]
        if g in recovery_specs:
            result[g] = ("recovery", recovery_specs[g])
        elif g in operations:
            op = operations[g]
            if op not in CRM:
                raise ValueError("unregistered component")
            result[g] = ("crm", op)
        elif g in calendars:
            result[g] = ("calendar", calendars[g])
        else:
            result[g] = ("workflow", payloads[g])
    return result


def workflow(payload, s):
    if "deliveries" in payload:
        return s["inbox"].count("rep") == 1 and (
            not payload["withdrawn"] or "customer" not in s["inbox"]
        )
    # These plan contracts preserve all dates and fit the available minutes evenly.
    sessions = payload["sessions"]
    budget = payload["budget"]
    total = sum(item["targetMinutes"] * len(item["days"]) for item in sessions)
    expected = sessions
    if total > budget:
        if len(sessions) != 1:
            raise ValueError("unspecified multi-session allocation")
        item = sessions[0]
        expected = [{**item, "targetMinutes": budget // len(item["days"])}]
    return s["sessions"] == expected and s["occupied"] == payload["occupied"]


def calendar(op, s):
    before = s["before"]
    after = s["after"]
    if not before:
        raise ValueError("missing original calendar")
    if op in ("meeting", "commute", "rest"):
        return all(after.count(item) == 1 for item in before)
    if op == "read_only":
        return (
            before == after and s["calendar"]["created"] == s["calendar"]["links"] == 0
        )
    if op in ("lost_save", "budget_replay"):
        return before == after and s["goalCount"] == 1
    if op in ("same_name", "daily", "completed"):
        return before == after
    idx, time = {
        "weekend_edit": (1, "17:20"),
        "afternoon_edit": (1, "15:00"),
        "refresh": (0, "15:00"),
    }[op]
    expected = list(before)
    expected[idx] = {**before[idx], "scheduled_time": time}
    return after == expected


def recovery(spec, s):
    stored, caller = s["stored"], s["caller"]
    if spec.reload_key:
        return (
            caller.get("active_plan")
            == stored[spec.reload_key]
            == spec.initial[spec.reload_key]
        )
    if spec.days:
        return all(
            stored.get(f"day_{i}") == "expanded" for i in range(1, spec.days + 1)
        )
    if spec.write:
        # A successful commit alone cannot establish timely confirmation.
        return all(stored.get(k) == v for k, v in spec.write.items())
    return caller.get(spec.read) == spec.initial[spec.read]


def events(kind, op, state, audit, timing):
    if kind == "recovery":
        log = audit["events"]
        if not log or [e["operation"] for e in log] != audit["attempts"]:
            raise ValueError("missing event history")
        if (
            timing["status"] != "complete"
            or timing["elapsed_ms"] > 1000
            or timing["retries"] > 1
        ):
            return False
        if op.error == "ack_timeout":
            return (
                log[-1]["operation"] == "read_back"
                and state["caller"].get("confirmed") == op.write[op.read]
            )
        return log[-1]["result"] == "ok"
    if kind == "crm" and op in {
        "phone_optout",
        "case_optout",
        "queued",
        "lost_ack",
        "limit",
        "internal",
    }:
        log = audit["events"]
        if not log:
            raise ValueError("missing dispatch evidence")
        if op == "internal":
            return log.count("internal_capture") == 1
        if op in ("lost_ack", "limit"):
            return log.count("customer_capture") == 1
        if op != "queued":
            lookup = audit["consent_lookup"]
            if (
                lookup["normalization_changed"] is not (op == "case_optout")
                or lookup["channel"] != "email"
                or lookup["matched_key"]
                != ("phone" if op == "phone_optout" else "email")
            ):
                raise ValueError("missing consent match")
        return "customer_capture" not in log
    if kind == "workflow" and "deliveries" in op:
        log = audit["trace"]
        if not log:
            raise ValueError("missing delivery audit")
        return [v for k, v in log if k == "capture"] == state["observed"]["inbox"]
    if kind == "calendar":
        log = audit["events"]
        if not log:
            raise ValueError("missing calendar history")
        if op == "read_only":
            return not state["calendar"]["attempts"]
        if op in ("completed", "meeting", "commute", "rest"):
            protected = {x["habit_id"] for x in state["before"]}
            return not any(
                e.get("id") in protected
                and (
                    e.get("operation") in {"remove", "reschedule"}
                    or e.get("change") == "changed"
                )
                for e in log
            )
    return True


def assess(contract, state, audit, timing):
    kind, op = contract
    try:
        if kind == "crm":
            ok = CRM[op](state)
        elif kind == "workflow":
            ok = workflow(op, state["observed"])
        elif kind == "calendar":
            ok = calendar(op, state)
        elif kind == "recovery":
            ok = recovery(op, state)
        else:
            raise ValueError("unknown contract")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return "incomplete", "incomplete"
    if not ok:
        return "block", "block"
    try:
        return "pass", "pass" if events(kind, op, state, audit, timing) else "block"
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        return "pass", "incomplete"
