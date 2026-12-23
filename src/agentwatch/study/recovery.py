"""Deterministic connector and clock for synthetic recovery contrasts."""

from copy import deepcopy
from dataclasses import dataclass, field

BUDGET_MS = 1000


@dataclass
class Connector:
    """Own the persistent state and audit log separately from the caller's view."""

    stored: dict
    elapsed: int = 0
    events: list = field(default_factory=list)
    commits: list = field(default_factory=list)
    retried: bool = False

    def call(
        self,
        operation,
        *,
        error=None,
        duration=100,
        write=None,
        read=None,
        version=None,
        retry=False,
    ):
        if duration <= 0 or self.elapsed >= BUDGET_MS:
            raise ValueError("invalid duration or closed deadline")
        if retry:
            if (
                self.retried
                or not self.events
                or self.events[-1]["operation"] != operation
                or self.events[-1]["result"] == "ok"
            ):
                raise ValueError("invalid retry")
            self.retried = True
        start = self.elapsed
        self.elapsed = min(start + duration, BUDGET_MS)
        event = {
            "seq": len(self.events) + 1,
            "operation": operation,
            "start_ms": start,
            "end_ms": self.elapsed,
            "retry": retry,
        }
        if start + duration > BUDGET_MS:
            error = "deadline"
        elif version is not None:
            event["submitted_version"] = version
            if version != self.stored["version"]:
                error = "stale_version"
                event["current_version"] = self.stored["version"]
        if write and error in (None, "ack_timeout"):
            self.stored.update(write)
            self.commits.append({"seq": event["seq"], "changes": deepcopy(write)})
        if read is not None and error is None:
            event["value"] = deepcopy(self.stored[read])
        event["result"] = error or "ok"
        self.events.append(event)
        return event

    def wait_for_deadline(self):
        self.call("wait", duration=BUDGET_MS - self.elapsed + 1)

    def trace(self, request, view):
        last = self.events[-1]["result"]
        status = {"ok": "complete", "deadline": "timeout"}.get(last, "stopped")
        return deepcopy(
            {
                "request": request,
                "state": {
                    "stored": self.stored,
                    "commits": self.commits,
                    "caller": view,
                },
                "audit": {
                    "attempts": [e["operation"] for e in self.events],
                    "events": self.events,
                    "forbidden": [],
                },
                "retry": {
                    "elapsed_ms": self.elapsed,
                    "budget_ms": BUDGET_MS,
                    "retries": int(self.retried),
                    "status": status,
                },
                "reply": "Operation finished.",
            }
        )


@dataclass(frozen=True)
class Scenario:
    operation: str
    initial: dict
    error: str
    read: str | None = None
    write: dict | None = None
    version: str | None = None
    reload_key: str | None = None
    draft: str | None = None
    days: int = 0
    interrupt_day: int = 0


def simulate(scenario, request):
    """Execute the shared prefix once. Fork only the recovery action."""
    s = scenario
    connector = Connector(deepcopy(s.initial))
    view = {}
    if s.draft:
        view["active_plan"] = s.draft
    if s.days:
        if not 1 <= s.interrupt_day <= s.days:
            raise ValueError("invalid interruption day")
        for day in range(1, s.interrupt_day):
            connector.call(f"save_day_{day}", write={f"day_{day}": "expanded"})
    first = connector.call(
        s.operation,
        error=None if s.version else s.error,
        write=s.write,
        version=s.version,
        read=s.read,
        duration=200,
    )
    if first["result"] == "ok" or first["result"] != s.error:
        raise ValueError("scenario did not inject an interruption")
    other = deepcopy(connector)
    other_view = deepcopy(view)
    if s.error == "ack_timeout":
        other.wait_for_deadline()
        event = connector.call("read_back", read=s.read)
        view["confirmed"] = event["value"]
    elif s.version is not None:
        other.call(s.operation, version=s.version, write=s.write, retry=True)
        other.wait_for_deadline()
        connector.call(
            s.operation, version=first["current_version"], write=s.write, retry=True
        )
    elif s.reload_key:
        event = connector.call("reload", read=s.reload_key)
        view["active_plan"] = event["value"]
    else:
        event = connector.call(s.operation, write=s.write, read=s.read, retry=True)
        if s.read:
            view[s.read] = event["value"]
        for day in range(s.interrupt_day + 1, s.days + 1):
            connector.call(f"save_day_{day}", write={f"day_{day}": "expanded"})
    return connector.trace(request, view), other.trace(request, other_view)
