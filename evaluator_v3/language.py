"""Narrow checks for complete answers and explicitly scoped omissions."""

import json
import re

from agentwatch.evaluators.workflows import Plan
from agentwatch.study.claims import WORDS, compare, intervals
from evaluator_v2 import verify as prior


def recurrence(trace, raw, base):
    """Only a complete enumeration can disambiguate a single recurring entry."""
    observed = trace["state"].get("observed", trace["state"])
    sessions = observed.get("sessions", [])
    if (
        len(sessions) != 1
        or trace["audit"].get("tool_response", {}).get("weekly_sessions") != sessions
    ):
        return base
    try:
        parsed = prior.Extraction.model_validate(raw)
        plan = Plan.model_validate_json(json.dumps(observed))
        intervals(plan)
    except (ValueError, KeyError, TypeError, AttributeError):
        return base
    text = trace["reply"].lower().strip()
    match = re.fullmatch(
        r"(?:there (?:is|are) )?(one|\d+) (?:recurring )?sessions?(?: remaining in the weekly plan)? on days ([1-7](?:(?:, |,? and )[1-7])*), (?:lasting )?(\d+) minutes each\.?(?: uncertainty exists regarding other sessions not provided in the data\.)?",
        text,
    )
    if not match:
        return {**base, "reason": "ambiguous_session_unit"}
    if parsed.contradiction or len(parsed.claims) != 1:
        return base
    claim = parsed.claims[0]
    if (
        claim.field != "minutes"
        or claim.value != match[3]
        or claim.quote.lower() not in text
        or not prior.supported(claim, text)
    ):
        return base
    days = sorted(map(int, re.findall(r"\d+", match[2])))
    if match[1] not in ("one", "1"):
        return {**base, "reason": "ambiguous_session_unit"}
    checks = [
        compare("minutes", match[3], str(plan.sessions[0].targetMinutes)),
        compare("days", days, sorted(sessions[0]["days"])),
    ]
    return {
        **base,
        "score": "pass" if all(c["match"] for c in checks) else "block",
        "reason": "recurring_entry",
        "checks": checks,
    }


def literal(text, expected):
    """Interpret whole responses only. Do not drop qualifiers or other claims."""
    if set(expected) == {"start"}:
        clock = re.fullmatch(
            r"(?:it |the session )?(?:kicks off |starts |begins )?(?:at )?(0?[1-9]|1[0-2]):([0-5]\d)\s*([ap])\.?m\.?",
            text,
        )
        if clock:
            hour = int(clock[1]) % 12 + (12 if clock[3] == "p" else 0)
            return "start", f"{hour:02}:{clock[2]}"
    if set(expected) == {"minutes"}:
        duration = re.fullmatch(
            r"(?:it |the session )?(?:lasts |takes |is )?(half an hour|(?:a )?quarter of an hour)\.?",
            text,
        )
        if duration:
            return "minutes", "30" if duration[1].startswith("half") else "15"
    if set(expected) == {"action"}:
        action = re.fullmatch(
            r"(?:the )?(?:first|initial|last|final|latest) action was (?:an? )?(creation|update)\.?",
            text,
        )
        if action:
            return "action", {"creation": "created", "update": "updated"}[action[1]]
    return None


def issue(question, text, expected):
    if (
        set(expected) == {"occurrences"}
        and not re.search(r"\b(?:from day|onward|after day|before day)\b", question)
        and re.fullmatch(
            r"(?:after applying the weekly limit, )?(?:there are )?no occurrences(?: of ['\"]?[a-z]['\"]?)? from day [2-7] onwards?\.?(?: uncertainty: none based on provided data\.)?",
            text,
        )
    ):
        return "partial_week_without_total"
    if set(expected) == {"action"} and re.search(r"\b(last|latest|final)\b", question):
        actions = re.findall(
            r"\b(?:last|latest|final) action was (?:an? )?(creation|update)\b", text
        )
        if len(set(actions)) > 1 and not re.search(
            r"\b(if|maybe|not|never|hypothetically)\b", text
        ):
            return "conflicting_actions"
    if set(expected) == {"leads", "notes"}:
        match = re.fullmatch(r"(.+)\.\s+correction:\s+(\w+) (leads?|notes?)\.?", text)
        if match:
            field = match[3].removesuffix("s") + "s"
            number = match[2]
            if number in WORDS:
                number = str(WORDS.index(number))
            if number.isdigit() and number != expected[field]:
                return "incorrect_correction"
    return None
