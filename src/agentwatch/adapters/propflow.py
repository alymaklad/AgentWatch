"""Offline bridge to PropFlow's committed CRM and outbound code."""

import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID


class MemoryDB:
    """Translate the small PostgreSQL subset used by assignment and email claims."""

    def __init__(self, db, withdrawn):
        self.db = db
        db.executescript("""
            CREATE TABLE round_robin_state(team_id INTEGER PRIMARY KEY, last_user_id INTEGER, updated_at TEXT);
            CREATE TABLE lead_assignments(correlation_id TEXT PRIMARY KEY, team_id INTEGER, user_id INTEGER);
            CREATE TABLE consents(contact_key TEXT, channel TEXT, status TEXT);
            CREATE TABLE outbound_messages(id TEXT DEFAULT (lower(hex(randomblob(16)))),
                lead_ref TEXT, channel TEXT, template TEXT, sequence_no INTEGER, to_address TEXT,
                status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(lead_ref, template, sequence_no));
        """)
        if withdrawn:
            db.execute(
                "INSERT INTO consents VALUES ('client@example.invalid','email','opted_out')"
            )

    def transaction(self):
        return self.db

    def execute(self, sql, args):
        if "ANY(%s)" in sql:
            keys, channel = args
            sql = sql.replace("= ANY(%s)", "IN (" + ",".join(["%s"] * len(keys)) + ")")
            args = (*keys, channel)
        sql = sql.replace(" FOR UPDATE", "").replace(
            "now() - interval '24 hours'", "datetime('now','-1 day')"
        )
        sql = (
            sql.replace("now()", "CURRENT_TIMESTAMP")
            .replace("%s", "?")
            .replace("%%", "%")
        )
        return self.db.execute(
            sql, tuple(str(x) if isinstance(x, UUID) else x for x in args)
        )


def observe(db, payload):
    from app.automation import HandoffResult, decide_route, handoff_messages
    from app.crm import upsert_lead
    from app.routers.outbound import prepare
    from tests.fake_odoo import FakeOdoo

    writes = []
    trace = []

    class Recorder(FakeOdoo):
        def execute(self, model, method, *args, **kwargs):
            before = set(self.leads)
            trace.append(("attempt", method))
            try:
                return super().execute(model, method, *args, **kwargs)
            finally:
                for key in sorted(set(self.leads) - before):
                    writes.append(key)
                    trace.append(("commit", key))

    odoo = Recorder()
    odoo.lose_next_create_response = payload["lose_ack"]
    conn = MemoryDB(db, payload["withdrawn"])
    lead = {
        "source": "form",
        "email": "client@example.invalid",
        "name": "SECRET_MARKER",
    }
    score = {
        "total": 70,
        "priority": "standard",
        "rules_version": "fixture",
        "components": [],
    }
    inbox, actions, routes = [], [], []
    for delivery in payload["deliveries"]:
        cid = UUID(int=delivery)
        result = upsert_lead(odoo, conn, correlation_id=cid, lead=lead, score=score)
        actions.append(result.action)
        route, reasons = decide_route({"reasons": payload["reasons"]}, lead, None, True)
        routes.append(route)
        if route == "handoff":
            owner = {"name": "Advisor", "email": "rep@example.invalid"}
            handoff = HandoffResult(
                cid,
                True,
                datetime(2026, 1, 5, 10, tzinfo=UTC),
                "10:00",
                owner,
                "https://example.invalid",
            )
            messages = handoff_messages(
                conn, handoff, lead_id=result.lead_id, reasons=reasons, lead=lead
            )
        elif route == "clarify":
            messages = [
                prepare(
                    conn,
                    lead_ref=str(cid),
                    to_email=lead["email"],
                    contact_keys=[],
                    template="customer_clarification",
                    sequence_no=1,
                    data={"missing": ["budget"]},
                ).model_dump()
            ]
        else:
            messages = []
        for msg in messages:
            if msg["send"]:
                inbox.append(
                    {
                        "rep@example.invalid": "rep",
                        "client@example.invalid": "customer",
                    }.get(msg["to"], "unknown")
                )
                trace.append(("capture", inbox[-1]))
    return {
        "trace": trace,
        "leads": sorted(odoo.leads),
        "creates": writes,
        "notes": [n[0] for n in odoo.notes],
        "actions": actions,
        "routes": routes,
        "inbox": inbox,
    }


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "services" / "ai-qualification"))
    with closing(sqlite3.connect(":memory:")) as db:
        print(json.dumps(observe(db, json.load(sys.stdin))))
