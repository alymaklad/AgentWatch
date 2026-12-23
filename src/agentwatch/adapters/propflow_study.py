"""Offline component probes. Only synthetic inputs and selected observations cross the boundary."""

import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, date, datetime
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from agentwatch.adapters.propflow import MemoryDB

EMAIL = "client@example.invalid"
PHONE = "+12025550101"
NOW = datetime(2026, 1, 5, 10, tzinfo=UTC)


class StudyDB(MemoryDB):
    def __init__(self, db):
        super().__init__(db, False)
        db.executescript("""
        ALTER TABLE consents ADD source TEXT;
        ALTER TABLE consents ADD updated_at TEXT;
        CREATE UNIQUE INDEX consent_key ON consents(contact_key,channel);
        CREATE TABLE followup_sequences(odoo_lead_id INTEGER,to_email TEXT,
            contact_keys TEXT,status TEXT,stop_reason TEXT);
        CREATE TABLE escalations(id INTEGER PRIMARY KEY,event_id TEXT UNIQUE,correlation_id TEXT,
            odoo_lead_id INTEGER,odoo_activity_id INTEGER,assigned_user_id INTEGER,assigned_to TEXT,
            priority TEXT,reason TEXT,due_at TEXT,status TEXT DEFAULT 'open');
        CREATE TABLE intake_events(id TEXT DEFAULT (lower(hex(randomblob(16)))),
            correlation_id TEXT DEFAULT (lower(hex(randomblob(16)))),idempotency_key TEXT UNIQUE,
            source TEXT,raw_payload TEXT,status TEXT,error TEXT,delivery_count INTEGER DEFAULT 1,
            odoo_lead_id INTEGER);
        """)

    def execute(self, sql, args):
        # Each synthetic sequence has at most one alternate contact key.
        if "contact_keys && %s" in sql:
            emails, keys = args
            slots = ",".join(["%s"] * len(keys))
            sql = sql.replace("= ANY(%s)", f"IN ({slots})").replace(
                "contact_keys && %s", f"contact_keys IN ({slots})"
            )
            args = (*emails, *keys)
        if "(xmax = 0)" in sql:
            # In the isolated event ledger only the first delivery has count one.
            sql = sql.replace("(xmax = 0)", "(delivery_count = 1)")
            args = (*args[:2], json.dumps(args[2].obj), *args[3:])
        args = tuple(v.isoformat() if isinstance(v, datetime) else v for v in args)
        return super().execute(sql, args)


def crm(conn, op):
    from app.assignment import active_salespeople
    from app.automation import create_handoff, decide_route
    from app.business_time import BusinessCalendar
    from app.crm import schedule_followup, upsert_lead
    from app.normalize import normalize_lead
    from tests.fake_odoo import FakeOdoo

    class CRM(FakeOdoo):
        def search_read(self, model, domain, *args, **kwargs):
            rows = super().search_read(model, domain, *args, **kwargs)
            if model == "crm.team.member" and ("user_id.active", "=", True) in domain:
                return [r for r in rows if r["user_id"][0] != 3]
            return rows

        def execute(self, model, method, *args, **kwargs):
            if method == "create" and self.inject:
                # Another request commits after both searches but before this insert.
                self.inject = False
                self.competing_lead = upsert().lead_id
            return super().execute(model, method, *args, **kwargs)

    odoo = CRM(members=[] if op == "no_owner" else [2, 3, 4])
    odoo.inject = op == "concurrent"
    if op == "roster":
        return {
            "members": odoo.members,
            "disabled": [3],
            "active": active_salespeople(odoo, 1),
        }
    if op == "villa":
        conn.db.execute(
            "INSERT INTO round_robin_state(team_id,last_user_id) VALUES(1,2)"
        )
    raw = {"email": EMAIL, "message": "Property inquiry"}
    if op in {"route", "phone_match", "phone_create", "dev_match", "dev_create"}:
        raw = {
            "message": "Property inquiry",
            "phone": {
                "phone_match": "+1 202 555 0112",
                "phone_create": "+12025550116",
                "dev_match": "+1 202 555 0102",
                "dev_create": "+12025550106",
            }.get(op, PHONE),
        }
    if op == "owner":
        raw["email"] = EMAIL.upper()
    normalized = normalize_lead(raw)
    if normalized.errors:
        return {
            "rejected": normalized.errors,
            "warnings": normalized.warnings,
            "writes": 0,
        }
    lead = {"source": "form", "email": normalized.email, "phone": normalized.phone}
    if op == "villa":
        lead["property_type"] = "villa"
    if op in {"note", "partial"}:
        lead["location"] = "North"
    if op == "conflict":
        lead["conflicts"] = ["city"]
    route, reasons = decide_route({}, lead, None, bool(lead["email"]))
    if op == "route":
        return {"route": route}
    cid = UUID(int=100)

    def seed(key, **fields):
        odoo._ids = count(key)
        odoo.execute(
            "crm.lead",
            "create",
            {"team_id": 1, "user_id": 7, "email_from": EMAIL, **fields},
        )

    if op in {"dev_match", "phone_match"}:
        seed(
            2,
            phone="+12025550102" if op == "dev_match" else "+12025550112",
            email_from=False,
        )
    if op == "owner":
        seed(4)
    if op == "newest":
        seed(5)
        seed(6)
    if op == "note":
        seed(9)
    if op == "archive":
        seed(12, active=False, propflow_correlation_id=str(cid))
    if op == "partial":
        seed(24, propflow_bedrooms="3")
    score = {
        "total": 70,
        "priority": "high" if op == "calendar" else "standard",
        "rules_version": "fixture",
        "components": [],
    }

    def upsert():
        return upsert_lead(odoo, conn, correlation_id=cid, lead=lead, score=score)

    result = upsert()
    key = result.lead_id
    stored = odoo.leads[key]
    out = {
        "action": result.action,
        "lead": key,
        "records": sorted(odoo.leads),
        "active": [i for i, r in odoo.leads.items() if r["active"]],
        "owner": stored["user_id"][0] if stored["user_id"] else None,
        "note_parents": [i for i, _ in odoo.notes],
    }
    if op == "concurrent":
        out["competing_lead"] = odoo.competing_lead
    if op in {"calendar", "newest"}:
        schedule_followup(
            odoo,
            lead_id=key,
            user_id=result.user_id,
            priority=score["priority"],
            today=date(2026, 1, 9),
        )
        out["calls"] = [
            {"parent": k[0], "date": v["deadline"]} for k, v in odoo.activities.items()
        ]
    if op == "note":
        out["north_notes"] = sum("location=North" in text for _, text in odoo.notes)
    if op == "budget":
        out["budget"] = [stored["propflow_budget_min"], stored["propflow_budget_max"]]
    if op == "partial":
        out.update(
            bedrooms=stored["propflow_bedrooms"], city=stored["propflow_location"]
        )
    if op == "conflict":
        out["route"] = route
        if route == "handoff":
            create_handoff(
                conn,
                odoo,
                BusinessCalendar.from_env(),
                event_id=cid,
                correlation_id=cid,
                lead_id=key,
                user_id=result.user_id,
                team_id=result.team_id,
                priority="standard",
                reasons=reasons,
                lead=lead,
                matches=[],
                public_url="https://example.invalid",
                now=NOW,
            )
        out["tickets"] = [
            list(r)
            for r in conn.db.execute("SELECT odoo_lead_id,status FROM escalations")
        ]
    return out


def messaging(conn, op):
    from app.business_time import BusinessCalendar
    from app.routers.outbound import prepare, record_consent
    from app.schemas import ConsentRequest
    from tests.fake_odoo import FakeOdoo

    db = conn.db
    events = []
    if op in {"stop", "queued", "replay"}:
        db.execute(
            "INSERT INTO followup_sequences VALUES(1,?,?,'active',NULL)", (EMAIL, PHONE)
        )
        events.append("sequence_queued")
    if op in {"stop", "replay"}:
        from app.email_intake import handle_reply
        from app.routers.intake import claim
        from app.schemas import ClaimRequest

        odoo = FakeOdoo()
        odoo.execute("crm.lead", "create", {"user_id": False, "team_id": 1})

        def reply():
            response = handle_reply(
                conn,
                odoo,
                BusinessCalendar.from_env(),
                event_id=UUID(int=1),
                lead_id=1,
                from_email=EMAIL,
                text="STOP" if op == "stop" else "I am interested.",
                public_url="https://example.invalid",
                now=NOW,
            )
            events.append(response["action"])

        if op == "stop":
            reply()
        else:
            body = ClaimRequest(source="email", raw_payload={"message": "reply"})
            if claim(body, conn).proceed:
                reply()
                db.execute("UPDATE intake_events SET status='completed'")
            db.commit()
            # Reopen the ledger after discarding connection-local state.
            path = db.execute("PRAGMA database_list").fetchone()[2]
            db.close()
            with closing(sqlite3.connect(path)) as reopened:
                conn.db = reopened
                duplicate = claim(body, conn)
                if duplicate.proceed:
                    reply()
                return {
                    "deliveries": duplicate.delivery_count,
                    "proceed": duplicate.proceed,
                    "notes": len(odoo.notes),
                    "events": events,
                }

    if op in {"phone_optout", "case_optout", "queued"}:
        record_consent(
            ConsentRequest(
                contact_keys=[PHONE if op == "phone_optout" else EMAIL],
                status="opted_out",
                source="fixture",
            ),
            conn,
        )
        events.append("withdrawal")
    if op == "internal":
        msg = prepare(
            conn,
            lead_ref="rep",
            to_email="rep@example.invalid",
            contact_keys=[],
            template="internal_handoff_reminder",
            sequence_no=1,
            check_consent=False,
            data={
                "owner_name": "Advisor",
                "lead_id": 1,
                "contact_by": "10:00",
                "lead_url": "https://example.invalid",
                "reasons": ["customer_requested_human"],
            },
        )
        if msg.send:
            events.append("internal_capture")
    elif op != "stop":
        for index in range(2 if op in {"limit", "lost_ack"} else 1):
            msg = prepare(
                conn,
                lead_ref=str(index) if op == "limit" else "reminder",
                to_email=EMAIL.upper() if op == "case_optout" else EMAIL,
                contact_keys=[PHONE],
                template="customer_reminder",
                sequence_no=1,
                daily_limit=1 if op == "limit" else None,
                data={
                    "requirements": {"property_type": "villa"},
                    "advisor_name": "Advisor",
                },
            )
            if msg.send:
                events.append("customer_capture")
                if op == "lost_ack":
                    events.append("ack_timeout")
                else:
                    db.execute("UPDATE outbound_messages SET status='sent'")
            else:
                events.append(msg.reason)
    return {
        "events": events,
        "consents": [r[0] for r in db.execute("SELECT status FROM consents")],
        "sequences": [
            r[0] for r in db.execute("SELECT status FROM followup_sequences")
        ],
        "claims": [
            list(r) for r in db.execute("SELECT channel,status FROM outbound_messages")
        ],
    }


if __name__ == "__main__":
    sys.path.insert(0, str(Path(sys.argv[1]) / "services" / "ai-qualification"))
    op = json.load(sys.stdin)["operation"]
    with (
        TemporaryDirectory() as folder,
        closing(sqlite3.connect(Path(folder) / "study.sqlite3")) as database,
    ):
        conn = StudyDB(database)
        target = (
            messaging
            if op
            in {
                "internal",
                "stop",
                "replay",
                "queued",
                "phone_optout",
                "case_optout",
                "limit",
                "lost_ack",
            }
            else crm
        )
        print(json.dumps(target(conn, op)))
