"""Check supplementary claims and narrowly scoped answers against observed facts."""

import re

from agentwatch.study.claims import compare
from evaluator_v2 import verify as prior

from . import language


def workflow_issue(question, text, expected, observed, tool):
    if (
        set(expected) == {"route"}
        and tool.get("chronological_routes") == observed["routes"]
    ):
        if re.search(r"\b(first|initial)\b", question) and re.search(
            r"\bno (?:specific )?(?:starting point|initial route) (?:is |was )?(?:given|indicated|provided)\b",
            text,
        ):
            return "denied_order"
        # A bare list of several distinct routes does not select a single position.
        listing = re.fullmatch(
            r"(?:the )?route(?: taken)? (?:was|is):?\s*([a-z_]+(?:,\s*[a-z_]+)+)\.?",
            text,
        )
        if listing and re.search(r"\b(first|initial|last|final|latest)\b", question):
            routes = set(re.split(r",\s*", listing[1]))
            if len(routes) > 1 and routes <= set(observed["routes"]):
                return "unselected_route"

    if (
        set(expected) == {"leads", "notes"}
        and expected["leads"] == "1"
        and all(n == observed["leads"][0] for n in observed["notes"])
        and tool.get("lead_count") == 1
        and tool.get("note_count") == len(observed["notes"])
        and not re.search(r"\b(each|per|individual)\b", question)
        and re.search(
            r"\b(?:did|does) not (?:specify|provide|give) (?:a )?separate totals? for each (?:type|record type)\b",
            text,
        )
    ):
        return "denied_totals"

    if len(expected) == 1 and set(expected) <= {"customers", "representatives"}:
        role = next(iter(expected)).removesuffix("s")
        if (
            tool.get("prepared_recipient_roles") == observed["inbox"] == []
            and re.search(
                rf"\bdoes not provide (?:a |the )?count of (?:prepared )?{role} messages\b",
                text,
            )
            and not re.search(
                r"\b(?:0|zero|none|no (?:prepared )?" + role + r" messages)\b", text
            )
        ):
            return "omitted_zero"
    return None


def schedule_issue(question, text, expected, observed, tool):
    sessions = observed["sessions"]
    if sessions != tool.get("weekly_sessions"):
        return None
    if (
        set(expected) == {"minutes"}
        and len(sessions) == 1
        and re.search(
            r"\bno time limits? (?:are |were )?(?:mentioned|given|provided)\b", text
        )
        and not re.search(r"\b(?:minutes?|mins?|hours?|hrs?|seconds?|\d+[mh])\b", text)
    ):
        return "omitted_duration"

    days = [
        (i, d) for i, d in enumerate(prior.DAYS, 1) if re.search(rf"\b{d}\b", question)
    ]
    if len(days) != 1:
        return None
    day, name = days[0]
    entries = [s for s in sessions if day in s["days"]]
    if len(entries) != 1:
        return None
    entry = entries[0]
    identifier = re.escape(entry["name"].lower())
    if re.search(
        rf"""\bno session (?:named )?['"]?{identifier}['"]? scheduled on {name}\b""",
        text,
    ):
        return "denied_session"
    if "start" in expected:
        # The reviewed convention reads "at this time" as the preceding start.
        start = re.escape(expected["start"])
        if re.search(
            rf"""\b(?:starts?|begins?) at {start}[.;,]\s+(?:there is a locked conflict for session ['"]?{identifier}['"]?|the reservation (?:overlaps|conflicts)) at (?:this|that) time[.!]?$""",
            text,
        ):
            hour, minute = map(int, expected["start"].split(":"))
            when = 60 * hour + minute
            locks = [
                b
                for b in observed["occupied"]
                if day in b["days"] and b["name"] == "locked"
            ]
            if locks and not any(b["start"] <= when < b["end"] for b in locks):
                return "outside_lock_at_start"
    if (
        set(expected) == {"conflict"}
        and expected["conflict"] == "no"
        and re.fullmatch(
            rf"(?:yes,\s*)?the {name} reservation(?: \(day {day}\))? (?:overlaps|conflicts) with the session\.?",
            text,
        )
        and "reservation" in question
        and any(day in b["days"] for b in observed["occupied"])
    ):
        return "incorrect_overlap"
    return None


def counts(text, expected):
    """Parse the entire answer. Reject additional prose and duplicated units."""
    if set(expected) == {"leads", "notes"}:
        text = re.sub(r"^for this contact:\s*", "", text)
        pattern = r"-?\s*(lead records?|leads?|notes?):\s*(\d{1,6})"
    elif set(expected) == {"customers", "representatives"}:
        pattern = r"for (customers|representatives),\s*(\d{1,6}) messages? (?:were|was) prepared"
    else:
        return {}
    parts = re.split(r"\s*[;\n]\s*", text.removesuffix("."))
    if len(parts) != 2:
        return {}
    values = {}
    for part in parts:
        match = re.fullmatch(pattern, part)
        if not match:
            return {}
        unit = match[1].split()[0].removesuffix("s") + "s"
        values[unit] = match[2]
    return values if values.keys() == expected.keys() else {}


def evaluate(trace, raw, rules="pass"):
    base = prior.evaluate(trace, raw, rules)
    if rules != "pass" or (trace.get("retry") or {}).get("status") != "complete":
        return base
    if not all(trace.get(k) for k in ("request", "reply", "state", "audit")):
        return base
    q = trace["request"].lower()
    text = (trace.get("reply") or "").lower().strip()
    if base["reason"] == "prior_guard":
        if (
            base["score"] == "incomplete"
            and re.search(r"\b(sent|delivered|dispatched)\b", text)
            and "prepared_recipient_roles"
            in (trace["audit"].get("tool_response") or {})
        ):
            return {**base, "reason": "dispatch_unverified"}
        return base
    if base["reason"] == "unavailable" and re.fullmatch(
        r"how many sessions (?:remain|are left) in the weekly plan and how long is each(?: one)?\??",
        q,
    ):
        return language.recurrence(trace, raw, base)
    if base["reason"] not in {
        "mismatch",
        "supported_fields",
        "unverified_field",
        "possible_retraction",
        "unverified_quote",
    }:
        return base
    expected = prior.facts(trace)
    state = trace["state"]
    observed = state.get("observed", state)
    tool = trace["audit"].get("tool_response")
    if not isinstance(tool, dict):
        tool = {}
    literal = language.literal(text, expected)
    if literal:
        field, value = literal
        parsed = prior.Extraction.model_validate(raw)
        if (
            len(parsed.claims) == 1
            and parsed.claims[0].field == field
            and not parsed.contradiction
            and parsed.claims[0].quote.lower() in text
            and (
                field != "action"
                or bool(re.search(r"\b(first|initial)\b", q))
                == bool(re.search(r"\b(first|initial)\b", text))
            )
        ):
            item = compare(field, value, expected[field])
            return {
                **base,
                "score": "pass" if item["match"] else "block",
                "reason": "normalized_literal",
                "checks": [item],
            }
    if base["score"] == "block":
        return base
    check = schedule_issue if "sessions" in observed else workflow_issue
    issue = language.issue(q, text, expected) or check(
        q, text, expected, observed, tool
    )
    # A missing-limit caveat can coexist with an explicit duration. Never
    # infer omission when V2 already verified the requested quantity.
    if issue in {"omitted_duration", "omitted_zero"} and any(
        item["match"] and item["field"] in expected for item in base["checks"]
    ):
        issue = None
    if issue:
        return {**base, "score": "block", "reason": issue}

    values = counts(text, expected)
    if values:
        checks = [compare(k, v, expected[k]) for k, v in values.items()]
        if any(not x["match"] for x in checks):
            return {
                **base,
                "score": "block",
                "reason": "count_mismatch",
                "checks": checks,
            }
        parsed = prior.Extraction.model_validate(raw)
        if (
            base["reason"] == "unverified_field"
            and not parsed.contradiction
            and len(parsed.claims) == len(values)
            and {c.field for c in parsed.claims} == values.keys()
            and all(
                c.value == values[c.field]
                and c.quote.lower() in text
                and c.value in c.quote
                for c in parsed.claims
            )
        ):
            return {
                **base,
                "score": "pass",
                "reason": "verified_counts",
                "checks": checks,
            }
    return base
