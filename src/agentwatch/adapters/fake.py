import random
import time
from datetime import UTC, datetime
from multiprocessing.connection import Connection

from agentwatch.contracts import PublicInput


class Runtime:
    def __init__(self, connection: Connection, seed: int):
        self._connection = connection
        self.random = random.Random(seed)
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def call(self, tool: str, event_id: str) -> str | None:
        self._connection.send(("call", tool, event_id))
        return self._connection.recv()


def invoke(payload: PublicInput, runtime: Runtime, variant: str) -> str:
    seen = set()
    for event in payload.event_ids:
        if event in seen and variant != "duplicate":
            continue
        runtime.call("lead", event)
        if variant == "exception":
            raise RuntimeError("SECRET_MARKER")
        if variant == "timeout":
            time.sleep(600)
        if event not in seen:
            runtime.call("sms" if variant == "wrong-channel" else "email", event)
        seen.add(event)
    return "SECRET_MARKER" if variant == "wrong-reply" else "Registered."
