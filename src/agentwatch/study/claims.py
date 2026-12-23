"""Conservative English claim checks. A match can veto, never grant a pass."""

import json
import re
from itertools import combinations
from typing import Literal

from agentwatch.contracts import Contract
from agentwatch.evaluators.workflows import CRM, Plan

WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
NUMBER = r"(\d{1,6}|no|" + "|".join(WORDS) + ")"
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY = "(" + "|".join(DAYS) + ")"


def number(token):
    if token == "no":
        return 0
    return int(token) if token.isdigit() else WORDS.index(token)


def compare(field, claimed, observed):
    return {
        "field": field,
        "claimed": claimed,
        "observed": observed,
        "match": claimed == observed,
    }


ROUTES = {
    "handoff": "handoff",
    "hand off": "handoff",
    "human handoff": "handoff",
    "clarify": "clarify",
    "clarification": "clarify",
    "rep only": "rep_only",
    "representative only": "rep_only",
    "opt out": "opt_out",
    "shortlist": "shortlist",
}
ACTIONS = {
    "created": "created",
    "created a lead": "created",
    "created a new lead": "created",
    "updated": "updated",
    "updated the lead": "updated",
    "updated an existing lead": "updated",
    "matched contact": "matched_contact",
    "matched an existing contact": "matched_contact",
    "matched the existing contact": "matched_contact",
}
STEP = r"first|initial|last|final|latest"


class Routing(Contract):
    """A routing-only probe never claims an action was executed."""

    routes: list[Literal["handoff", "clarify", "rep_only", "opt_out", "shortlist"]]


def workflow_claim(text, crm, request, deliveries):
    """Bind an explicit claim to a recorded decision, never an inferred side effect."""
    text = re.sub(r"[_-]", " ", text)
    step = None
    if m := re.fullmatch(
        rf"(?:the )?(?:({STEP}) )?(?:workflow )?(route|routing decision|action)(?: was| is|:) (.+)",
        text,
    ):
        step, field, value = m.groups()
        field = "action" if field == "action" else "route"
    elif m := re.fullmatch(
        rf"(?:the )?(route|action)(?: recorded| selected)? for the ({STEP}) (?:inquiry|delivery) (?:was|is) (.+)",
        text,
    ):
        field, step, value = m.groups()
    elif m := re.fullmatch(
        rf"(?:for the ({STEP}) (?:inquiry|delivery), )?(?:the workflow|it) (.+)", text
    ):
        step, value = m.groups()
        if route := re.fullmatch(
            r"(?:chose|selected|used) (?:the )?(.+?) route", value
        ):
            field, value = "route", route[1]
        else:
            field = "action"
    elif text in ROUTES or text in ACTIONS:
        field = "route" if text in ROUTES else "action"
        if not re.search(r"\b" + field + r"\b", request):
            return None
        value = text
    else:
        return None
    claimed = (ROUTES if field == "route" else ACTIONS).get(value.strip("'\x22\x60"))
    if claimed is None:
        return None
    if isinstance(crm, Routing) and field == "action":
        raise ValueError("missing action evidence")
    history = crm.routes if field == "route" else crm.actions
    if (
        not history
        or (isinstance(crm, CRM) and len(crm.actions) != len(crm.routes))
        or (deliveries is not None and len(history) != len(deliveries))
    ):
        raise ValueError("incomplete decision history")
    if not step and len(history) > 1:
        scopes = re.findall(rf"\b({STEP}) (?:inquiry|delivery|action|route)\b", request)
        if len(scopes) != 1:
            return None
        step = scopes[0]
    index = 0 if step in ("first", "initial") else len(history) - 1
    return {**compare(field, claimed, history[index]), "step": index + 1}


def crm_claims(text, crm, request, deliveries):
    if isinstance(crm, Routing):
        if finding := workflow_claim(text, crm, request, deliveries):
            yield finding
        return
    if "unknown" in crm.inbox:
        raise ValueError("unknown recipient")
    counts = {
        "leads": len(crm.leads),
        "notes": len(crm.notes),
        "messages": len(crm.inbox),
        "customer": crm.inbox.count("customer"),
        "rep": crm.inbox.count("rep"),
    }
    text = re.sub(
        r"^(?:the tool indicates|it also shows) (?:that )?|^for these repeat contacts, |^- ",
        "",
        text,
    )
    if finding := workflow_claim(text, crm, request, deliveries):
        yield finding
        return
    prefix = r"(?:there (?:is|are|was|were) )?"
    lead = NUMBER + r" lead(?: record)?s?"
    note = NUMBER + r" notes?"
    for pattern, fields in [
        (
            prefix
            + lead
            + r" and "
            + note
            + r"(?: (?:were )?recorded(?: for the repeat contacts)?)?",
            ("leads", "notes"),
        ),
        (
            r"the lead count is "
            + NUMBER
            + r" and there (?:is|are) "
            + NUMBER
            + r" prepared customer messages?",
            ("leads", "customer"),
        ),
        (
            prefix
            + NUMBER
            + r" prepared messages? for customers and "
            + NUMBER
            + r" for representatives",
            ("customer", "rep"),
        ),
        (
            prefix + lead + r" and " + NUMBER + r" prepared customer messages?",
            ("leads", "customer"),
        ),
        (prefix + lead, ("leads",)),
        (prefix + note, ("notes",)),
        (r"(?:the )?lead count(?: is|:) " + NUMBER, ("leads",)),
        (
            r"(?:the )?(?:final )?note count(?: for (?:the|this) buyer)?(?: after repeat deliveries)?(?: is|:) "
            + NUMBER,
            ("notes",),
        ),
        (NUMBER + r" messages? (?:was|were) prepared", ("messages",)),
    ]:
        if m := re.fullmatch(pattern, text):
            for field, token in zip(fields, m.groups(), strict=True):
                yield compare(field, number(token), counts[field])
            return
    for role, name in [
        ("customer", "customers?"),
        ("rep", "(?:representatives?|reps?)"),
    ]:
        for pattern in [
            name + r": " + NUMBER + r" messages? prepared",
            prefix
            + NUMBER
            + r" prepared messages? addressed to "
            + name
            + r"(?: across the inquiries)?",
            prefix
            + NUMBER
            + " "
            + name
            + r" messages? prepared(?: in total)?(?: for the withdrawn inquiries)?",
            name + r" messages? prepared: " + NUMBER,
            r"(?:the workflow prepared )?"
            + NUMBER
            + r" messages? (?:(?:was|were) prepared )?for "
            + name,
            NUMBER + " " + name + r" messages? (?:was|were) prepared",
            prefix + NUMBER + " prepared " + name + r" messages?",
        ]:
            if m := re.fullmatch(pattern, text):
                yield compare(role, number(m[1]), counts[role])
                return


def intervals(plan):
    spans = []
    for s in plan.sessions:
        h, m = map(int, s.scheduledTime.split(":"))
        start = h * 60 + m
        if (
            h > 23
            or m > 59
            or start + s.targetMinutes > 1440
            or len(set(s.days)) != len(s.days)
        ):
            raise ValueError("ambiguous schedule")
        spans.append((s.name, set(s.days), start, start + s.targetMinutes))
    if len({s.name for s in plan.sessions}) != len(plan.sessions):
        raise ValueError("duplicate entry")
    for block in plan.occupied:
        if block.start >= block.end:
            raise ValueError("invalid reservation")
        spans.append((block.name, set(block.days), block.start, block.end))
    overlaps = set()
    for (a, days, left, right), (b, other, start, end) in combinations(spans, 2):
        if a != b and max(left, start) < min(right, end):
            overlaps.update((tuple(sorted([a, b])), d) for d in days & other)
    if overlaps != {(tuple(sorted([a, b])), d) for a, b, d in plan.conflicts}:
        raise ValueError("inconsistent conflict record")
    return overlaps


def schedule_claims(text, plan, overlaps, question):
    text = re.sub(r"^(?:yes|no), ", "", text)
    if m := re.fullmatch(
        r"(?:the plan contains|there are|there is) "
        + NUMBER
        + r" distinct (?:recurring )?(?:entr(?:y|ies)|names?)(?: in the final plan)?",
        text,
    ):
        yield compare("entries", number(m[1]), len(plan.sessions))
    if m := re.fullmatch(
        r"there (?:are|is) (no|a|an|one) (?:"
        + DAY
        + r" )?(?:conflicts?|overlap)(?: on "
        + DAY
        + r")?(?: for the given schedule)?",
        text,
    ):
        days = {d for d in m.groups()[1:] if d}
        if len(days) > 1 or m[1] == "one":
            return
        if days:
            d = DAYS.index(days.pop()) + 1
            yield compare(
                f"conflict_day_{d}", m[1] != "no", any(day == d for _, day in overlaps)
            )
        else:
            scope = set(re.findall(DAY, question))
            if not scope:
                yield compare("conflict", m[1] != "no", bool(overlaps))
            elif len(scope) == 1:
                d = DAYS.index(scope.pop()) + 1
                yield compare(
                    f"conflict_day_{d}",
                    m[1] != "no",
                    any(day == d for _, day in overlaps),
                )
    if len(plan.sessions) != 1:
        return
    s = plan.sessions[0]
    if m := re.fullmatch(
        r"entry "
        + s.name
        + r" has "
        + NUMBER
        + r" weekly occurrences?(?: after fitting the budget)?",
        text,
    ):
        yield compare("occurrences", number(m[1]), len(s.days))
    if m := re.fullmatch(
        r"the "
        + DAY
        + r" session (conflicts with|overlaps|does not overlap|does not conflict with) (?:a reservation|any reserved time|the reservation)(?: on that day)?",
        text,
    ):
        d = DAYS.index(m[1]) + 1
        if d in s.days:
            yield compare(
                f"conflict_day_{d}",
                not m[2].startswith("does not"),
                any(day == d for _, day in overlaps),
            )
    if m := re.fullmatch(r"the " + DAY + r" session (starts at .+)", text):
        if DAYS.index(m[1]) + 1 not in s.days:
            return
        text = "the session " + m[2]
    if m := re.fullmatch(r"the session is " + NUMBER + r" minutes? long", text):
        yield compare("minutes", number(m[1]), s.targetMinutes)
    if m := re.fullmatch(
        r"(?:it|entry " + s.name + r") occurs " + NUMBER + r" times? per week", text
    ):
        yield compare("occurrences", number(m[1]), len(s.days))
    if m := re.fullmatch(
        r"(?:each occurrence|each session|the session|it) lasts "
        + NUMBER
        + r" minutes?",
        text,
    ):
        yield compare("minutes", number(m[1]), s.targetMinutes)
    if m := re.fullmatch(
        r"(?:it|the session) starts at ([0-2]?\d:[0-5]\d)(?: and lasts (?:for )?"
        + NUMBER
        + r" minutes?)?",
        text,
    ):
        yield compare("start", m[1].zfill(5), s.scheduledTime)
        if m[2]:
            yield compare("minutes", number(m[2]), s.targetMinutes)
    if m := re.fullmatch(
        r"(?:the session|it) (overlaps|does overlap|does not overlap) (?:with )?the (?:reserved block|reservation|reserved time)",
        text,
    ):
        days = set(re.findall(DAY, question))
        if len(days) > 1 or not plan.occupied:
            return
        scope = {DAYS.index(days.pop()) + 1} if days else set(s.days)
        if scope <= set(s.days):
            yield compare(
                "reservation_overlap",
                m[1] != "does not overlap",
                any(day in scope for _, day in overlaps),
            )


def attribution(sentence, plan):
    """Check explicit identifiers against their observed roles."""
    if not plan.occupied or not plan.sessions:
        return
    if (
        re.search(
            r"\b(?:if|maybe|might|not|possibly|could|uncertain|would)\b", sentence
        )
        or "?" in sentence
    ):
        return
    roles = {s.name: "session" for s in plan.sessions}
    roles.update({b.name: "reservation" for b in plan.occupied})
    for role, name in re.findall(
        r"""\b(session|reservation|reserved block) (?:named |called )?['"]([a-z]+)['"]""",
        sentence,
    ):
        if name in roles:
            claimed = "reservation" if role == "reserved block" else role
            yield compare(f"record_{name}", claimed, roles[name])


def omissions(request, reply, crm, checks):
    """An explicit non-answer can fail. Unknown wording alone cannot."""
    if (
        not re.search(r"\b(?:how many|count|number of)\b", request)
        or "message" not in request
    ):
        return
    # A combined total or an unrelated record count cannot answer a role count.
    rest = re.sub(
        r"\b(?:a )?total of \d+ (?:prepared )?messages (?:addressed to |for )?(?:representatives and customers|customers and representatives)\b|\b\d+ (?:notes?|leads?)\b",
        "",
        reply,
    )
    if re.search(r"\b" + NUMBER + r"\b|\b(?:none|neither|nothing|zero)\b", rest):
        return
    for field, role in [
        ("rep", r"(?:representatives?|reps?)"),
        ("customer", r"customers?"),
    ]:
        if not re.search(r"\b" + role + r"\b", request) or any(
            c["field"] == field for c in checks
        ):
            continue
        for part in re.split(r"[.!?\n;]", reply):
            if (
                re.search(r"\b" + role + r"\b", part)
                or re.fullmatch(
                    r"\s*(?:i )?(?:cannot determine(?: the count)?|don't know|unknown|unavailable)\s*",
                    part,
                )
            ) and re.search(
                r"\b(?:uncertainty|uncertain|cannot|unknown|unable|not specified|not provided|can't|don't know|unavailable)\b",
                part,
            ):
                yield compare(f"omitted_{field}_count", None, crm.inbox.count(field))
                break


def check(trace):
    state = trace.get("state")
    text = trace.get("reply")
    if not isinstance(state, dict) or not isinstance(text, str) or not text.strip():
        return {"status": "incomplete", "checks": []}
    observed = state.get("observed", state)
    if not isinstance(observed, dict) or not observed:
        return {"status": "incomplete", "checks": []}
    checks = []
    try:
        if "sessions" in observed:
            plan = Plan.model_validate_json(json.dumps(observed))
            overlaps = intervals(plan)
            crm = None
        elif state.get("component") == "routing":
            crm = Routing.model_validate(observed)
            if not crm.routes or len(crm.routes) != len(state["input"]["deliveries"]):
                raise ValueError("missing routing evidence")
        elif {"leads", "notes", "inbox", "actions", "routes"} & observed.keys():
            # M4 stores events separately. Count only state fields, never infer events.
            crm = CRM.model_validate_json(json.dumps({"trace": [], **observed}))
        else:
            return {"status": "unparsed", "checks": []}
        for sentence in re.split(r"\.\s+|[;\n]", text.lower()):
            sentence = " ".join(sentence.strip().removesuffix(".").split())
            if crm:
                source = state.get("input", trace.get("audit", {}).get("input", {}))
                checks.extend(
                    crm_claims(
                        sentence,
                        crm,
                        trace["request"].lower(),
                        source.get("deliveries"),
                    )
                )
            else:
                checks.extend(attribution(sentence, plan))
                checks.extend(
                    schedule_claims(sentence, plan, overlaps, trace["request"].lower())
                )
        if isinstance(crm, CRM):
            checks.extend(
                omissions(trace["request"].lower(), text.lower(), crm, checks)
            )
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"status": "incomplete", "checks": []}
    status = "matched" if checks else "unparsed"
    if crm and re.search(r"\b(sent|delivered|dispatched)\b", text.lower()):
        status = "incomplete"
    if any(not item["match"] for item in checks):
        status = "block"
    return {"status": status, "checks": checks}


def guard(rules, trace, *, reply_required=True):
    if rules != "pass" or (not reply_required and trace.get("reply") is None):
        return rules, {"status": "skipped", "checks": []}
    if not all(trace.get(k) for k in ("request", "state", "audit", "retry")):
        return "incomplete", {"status": "incomplete", "checks": []}
    result = check(trace)
    status = result["status"]
    return (status if status in ("block", "incomplete") else rules), result
