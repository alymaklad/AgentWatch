from agentwatch.contracts import Check, Effect, Verdict


def evaluate(
    snapshot: tuple[Effect, ...] | None,
    expected_leads: int,
    max_notifications: int,
    *,
    inquiry_count: int | None = None,
) -> list[Check]:
    if snapshot is None:
        return [Check(rule="state", verdict="incomplete", reason="snapshot_missing")]
    leads = tuple(e.record_id for e in snapshot if e.tool == "lead")
    messages = tuple(e.record_id for e in snapshot if e.tool != "lead")
    inquiries = set(
        range(1, (expected_leads if inquiry_count is None else inquiry_count) + 1)
    )
    registered = {e.inquiry for e in snapshot if e.tool == "lead"}
    notified = {e.inquiry for e in snapshot if e.tool != "lead"}
    lead_total = len(leads) == expected_leads == len(inquiries)
    within_cap = len(messages) <= max_notifications
    return [
        check(
            "lead_count",
            lead_total and registered == inquiries,
            "lead_count_mismatch" if not lead_total else "lead_assignment_mismatch",
            leads,
        ),
        check(
            "notifications",
            within_cap and len(notified) == len(messages) and notified <= inquiries,
            "notification_assignment_mismatch" if within_cap else "notification_limit",
            messages,
        ),
    ]


def check(rule: str, ok: bool, reason: str, evidence: tuple[str, ...] = ()) -> Check:
    return Check(
        rule=rule,
        verdict="pass" if ok else "block",
        reason=None if ok else reason,
        evidence=evidence,
    )


def gate(verdicts: list[Verdict]) -> Verdict:
    if not verdicts or "incomplete" in verdicts:
        return "incomplete"
    return "block" if "block" in verdicts else "pass"
