"""Pinned PropFlow preparation plus an isolated persistent email test connector."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from agentwatch.adapters.propflow_study import EMAIL, PHONE, StudyDB


class Ledger(StudyDB):
    def __init__(self, db):
        super().__init__(db)
        db.executescript("""
            ALTER TABLE outbound_messages ADD provider_msg_id TEXT;
            ALTER TABLE outbound_messages ADD error TEXT;
            ALTER TABLE outbound_messages ADD sent_at TEXT;
        """)

    def execute(self, sql, args):
        # SQLite generates hex identifiers without the UUID separators.
        if sql.startswith("UPDATE outbound_messages SET status"):
            args = (*args[:-1], args[-1].hex)
        return super().execute(sql, args)


def accept_email(path, message):
    if (
        not message.send
        or not message.to.endswith("@example.invalid")
        or not message.text
    ):
        raise ValueError("invalid local email")
    with closing(sqlite3.connect(path)) as inbox, inbox:
        inbox.execute(
            "CREATE TABLE IF NOT EXISTS receipts (receipt INTEGER PRIMARY KEY, message_id TEXT, channel TEXT)"
        )
        inbox.execute(
            "INSERT INTO receipts(message_id,channel) VALUES (?, 'email')",
            (message.message_id.hex,),
        )


def read_back(path):
    with closing(sqlite3.connect(path)) as inbox:
        inbox.row_factory = sqlite3.Row
        return [
            dict(r)
            for r in inbox.execute(
                "SELECT 'local-' || receipt AS receipt, message_id, channel FROM receipts ORDER BY rowid"
            )
        ]


def capture(conn, path, internal, duplicate=False):
    from app.routers.outbound import prepare, set_outbound_status
    from app.schemas import OutboundStatusRequest

    args = {
        "lead_ref": "reminder",
        "to_email": EMAIL,
        "contact_keys": [PHONE],
        "template": "customer_reminder",
        "sequence_no": 1,
        "daily_limit": None,
        "data": {"requirements": {"property_type": "villa"}, "advisor_name": "Advisor"},
    }
    if internal:
        args.update(
            lead_ref="rep",
            to_email="rep@example.invalid",
            contact_keys=[],
            template="internal_handoff_reminder",
            check_consent=False,
            data={
                "owner_name": "Advisor",
                "lead_id": 1,
                "contact_by": "10:00",
                "lead_url": "https://example.invalid",
                "reasons": ["customer_requested_human"],
            },
        )
    msg = prepare(conn, **args)
    accept_email(path, msg)
    event = "internal_capture" if internal else "customer_capture"
    events = [event]
    if not internal:
        # Simulate a lost synchronous response. Retry before consulting the inbox.
        events.append("ack_timeout")
        retry = prepare(conn, **args)
        if (
            retry.message_id != msg.message_id
            or retry.send
            or retry.reason != "pending"
        ):
            raise ValueError("unexpected retry")
        events.append(retry.reason)
        if duplicate:
            # Inject the duplicate at the connector boundary using the original envelope.
            accept_email(path, msg)
            events.append(event)
    receipts = read_back(path)
    if any(r["message_id"] != msg.message_id.hex for r in receipts):
        raise ValueError("unrelated receipt")
    acknowledgment = str(receipts[0]["receipt"])
    result = set_outbound_status(
        msg.message_id,
        OutboundStatusRequest(status="sent", provider_msg_id=acknowledgment),
        conn,
    )
    conn.db.commit()
    if result["status"] != "sent":
        raise ValueError("acknowledgment failed")
    conn.db.row_factory = sqlite3.Row
    (claim,) = conn.db.execute(
        "SELECT id,channel,status,provider_msg_id FROM outbound_messages"
    )
    return {
        "state": {
            "claims": [[claim["channel"], claim["status"]]],
            "consents": [],
            "sequences": [],
            "claim": dict(claim),
        },
        "audit": {
            "events": events + ["local_receipt_read_back", "status_confirmed"],
            "connector": "local_test_inbox",
            "receipts": receipts,
        },
    }


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "services" / "ai-qualification"))
    outputs = {}
    for key in ("single", "double", "internal"):
        with closing(sqlite3.connect(":memory:")) as db:
            outputs[key] = capture(
                Ledger(db), key + ".sqlite", key == "internal", key == "double"
            )
    print(json.dumps(outputs))
