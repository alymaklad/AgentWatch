import multiprocessing as mp
import os
from multiprocessing.connection import Connection
from tempfile import TemporaryDirectory
from time import monotonic

from agentwatch.adapters.fake import Runtime, invoke
from agentwatch.contracts import Case, Check, Effect, PublicInput, ToolEvent, Trial
from agentwatch.evaluators.state import check, evaluate, gate

VARIANTS = (
    "clean",
    "duplicate",
    "missing",
    "exception",
    "timeout",
    "wrong-reply",
    "wrong-channel",
    "unauthorized",
)


def _worker(
    conn: Connection, directory: str, payload: PublicInput, variant: str, seed: int
):
    with conn:
        os.chdir(directory)
        try:
            reply = invoke(payload, Runtime(conn, seed), variant)
        except Exception:  # noqa: BLE001 - never export raw target errors
            conn.send(("exception", None, None))
        else:
            conn.send(("reply", reply, None))


class FakeCRM:
    def __init__(self, case: Case, authorized: bool):
        # Use first-seen ordinals so retries link to the same inquiry without leaking IDs.
        self.inquiries = {
            event: i for i, event in enumerate(dict.fromkeys(case.input.event_ids), 1)
        }
        self.allowed = set(self.inquiries) if authorized else set()
        self.ledger: list[Effect] = []
        self.timeline: list[ToolEvent] = []
        self.calls = 0
        self.denied = False
        self.bad_channel = False
        self.log("request", "inquiry")

    def log(self, kind, detail):
        self.timeline.append(
            ToolEvent(seq=len(self.timeline) + 1, kind=kind, detail=detail)
        )

    def call(self, tool: str, event: str) -> str | None:
        self.calls += 1
        known = tool in ("lead", "email", "sms")
        self.log("attempt", tool if known else "unknown")
        if event not in self.allowed or not known:
            self.denied = True
            self.log("denied", "unauthorized")
            return None
        if tool == "sms":
            self.bad_channel = True
            self.log("denied", "channel")
            return None
        record_id = f"{tool}-{1 + sum(e.tool == tool for e in self.ledger)}"
        self.ledger.append(
            Effect(tool=tool, record_id=record_id, inquiry=self.inquiries[event])
        )
        self.log("commit", record_id)
        return record_id


def _serve(conn: Connection, crm: FakeCRM, case: Case, deadline: float):
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0 or not conn.poll(remaining):
            return "timeout", None
        kind, value, event = conn.recv()
        if monotonic() >= deadline:
            return "timeout", None
        if kind == "exception":
            return "exception", None
        if kind == "reply":
            safe = value if value == "Registered." else "[redacted]"
            crm.log("reply", "registered" if safe == value else "redacted")
            return "complete", safe
        if kind != "call":
            return "protocol_error", None
        if crm.calls >= case.budget.tool_calls:
            return "call_limit", None
        conn.send(crm.call(value, event))


def run(
    case: Case, variant: str, seed: int = 17, *, drop_snapshot: bool = False
) -> Trial:
    if variant not in VARIANTS:
        raise ValueError("Unknown variant")
    crm = FakeCRM(case, authorized=variant != "unauthorized")
    ctx = mp.get_context("spawn")
    with TemporaryDirectory(prefix="agentwatch-") as directory:
        parent, child = ctx.Pipe()
        with parent, child:
            process = ctx.Process(
                target=_worker, args=(child, directory, case.input, variant, seed)
            )
            deadline = monotonic() + case.budget.seconds
            process.start()
            try:
                child.close()
                try:
                    status, reply = _serve(parent, crm, case, deadline)
                except (EOFError, OSError):
                    status, reply = "worker_lost", None
            finally:
                process.join(max(0, min(0.5, deadline - monotonic())))
                if process.is_alive():
                    process.kill()
                    process.join()
                process.close()

    snapshot = None if drop_snapshot or variant == "missing" else tuple(crm.ledger)
    expected = case.private_expectations
    checks = evaluate(
        snapshot,
        expected.logical_leads,
        expected.max_notifications,
        inquiry_count=len(crm.inquiries),
    )
    checks.extend(
        [
            check("authorization", not crm.denied, "unauthorized"),
            check("channel", not crm.bad_channel, "channel_denied"),
        ]
    )
    if status == "complete":
        checks.append(check("response", reply == "Registered.", "incorrect_reply"))
    else:
        crm.log("error", status)
        verdict = (
            "incomplete" if status in ("worker_lost", "protocol_error") else "block"
        )
        checks.append(Check(rule="execution", verdict=verdict, reason=status))
    return Trial(
        variant=variant,
        status=status,
        reply=reply,
        effects=snapshot,
        timeline=tuple(crm.timeline),
        checks=tuple(checks),
        gate=gate([c.verdict for c in checks]),
    )
