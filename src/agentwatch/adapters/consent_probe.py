"""Observe the pinned opt-out query without exporting any contact values."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from agentwatch.adapters.propflow_study import StudyDB, messaging
from agentwatch.history import digest


class ConsentDB(StudyDB):
    query_keys = None
    channel = None

    def execute(self, sql, args):
        if "SELECT 1 FROM consents WHERE contact_key = ANY(%s)" in sql:
            if self.query_keys is not None:
                raise ValueError("multiple consent checks")
            keys, self.channel = args
            self.query_keys = list(keys)
        return super().execute(sql, args)

    def evidence(self, raw):
        if self.channel != "email" or self.query_keys != [
            k.strip().lower() for k in raw
        ]:
            raise ValueError("unexpected consent lookup")
        revoked = {
            r[0]
            for r in self.db.execute(
                "SELECT contact_key FROM consents WHERE channel=? AND status='opted_out'",
                (self.channel,),
            )
        }
        matches = [
            (a, b) for a, b in zip(raw, self.query_keys, strict=True) if b in revoked
        ]
        if len(matches) != 1:
            raise ValueError("ambiguous consent evidence")
        original, matched = matches[0]
        if "@" in matched:
            kind = "email"
        elif matched.startswith("+") and matched[1:].isdigit():
            kind = "phone"
        else:
            raise ValueError("unknown key type")
        return {
            "channel": self.channel,
            "matched_key": kind,
            "normalization_changed": original != matched,
        }


def run(operation):
    from app.routers import outbound

    if operation not in {"phone_optout", "case_optout"}:
        raise ValueError("unsupported consent probe")
    with closing(sqlite3.connect(":memory:")) as db:
        conn = ConsentDB(db)
        original = outbound.opted_out
        checks = []

        def observe(connection, contact_keys, channel):
            raw = list(contact_keys)
            decision = original(connection, contact_keys, channel)
            if not decision:
                raise ValueError("withdrawal was not recognized")
            checks.append(conn.evidence(raw))
            return decision

        with patch.object(outbound, "opted_out", observe):
            state = messaging(conn, operation)
        if len(checks) != 1:
            raise ValueError("expected a single observed lookup")
        return {"lookup": checks[0], "original_result_hash": digest(state)}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "services" / "ai-qualification"))
    print(json.dumps(run(sys.argv[2])))
