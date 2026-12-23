"""SQLite job queue for a single local worker, with fenced retries."""

import json
import sqlite3
import time
from contextlib import contextmanager
from uuid import uuid4

from agentwatch.history import digest

LEASE = 15
RETENTION = 30 * 86400


class Store:
    def __init__(self, root):
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "review.sqlite3"
        with self.connection() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS jobs(
             id TEXT PRIMARY KEY,workspace TEXT NOT NULL, request_key TEXT NOT NULL,
             config TEXT NOT NULL, created REAL NOT NULL, status TEXT NOT NULL,
             attempt INTEGER DEFAULT 0, lease REAL, finished REAL, gate TEXT, result TEXT, checksum TEXT,
             UNIQUE(workspace,request_key));
            CREATE TABLE IF NOT EXISTS attempts(
             job TEXT, number INTEGER, started REAL, ended REAL, status TEXT,
             PRIMARY KEY(job,number));
            CREATE TABLE IF NOT EXISTS reviews(
             id TEXT PRIMARY KEY,job TEXT, reviewer TEXT, label TEXT, reason TEXT,
             rubric TEXT, evidence TEXT, created REAL);
            """)

    @contextmanager
    def connection(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def enqueue(self, workspace, key, config):
        payload = json.dumps(config, sort_keys=True)
        with self.connection(True) as db:
            old = db.execute(
                "SELECT id,config FROM jobs WHERE workspace=? AND request_key=?",
                (workspace, key),
            ).fetchone()
            if old:
                if old["config"] != payload:
                    raise ValueError("request key reused")
                return old["id"]
            job = uuid4().hex
            db.execute(
                "INSERT INTO jobs(id,workspace,request_key,config,created,status) VALUES(?,?,?,?,?,'queued')",
                (job, workspace, key, payload, time.time()),
            )
            return job

    def claim(self):
        with self.connection(True) as db:
            now = time.time()
            row = db.execute(
                """SELECT * FROM jobs WHERE status='queued' OR
                (status='running' AND lease<=?) ORDER BY created LIMIT 1""",
                (now,),
            ).fetchone()
            if not row:
                return None
            job = row["id"]
            number = row["attempt"] + 1
            if number > 1:
                db.execute(
                    "UPDATE attempts SET status='expired',ended=? WHERE job=? AND number=?",
                    (now, job, number - 1),
                )
            db.execute(
                "UPDATE jobs SET status='running',attempt=?,lease=? WHERE id=?",
                (number, now + LEASE, job),
            )
            db.execute(
                "INSERT INTO attempts VALUES(?,?,?,NULL,'running')", (job, number, now)
            )
            return job, number, json.loads(row["config"])

    def renew(self, job, number):
        with self.connection(True) as db:
            now = time.time()
            return (
                db.execute(
                    """UPDATE jobs SET lease=? WHERE id=? AND attempt=? AND status='running' AND lease>?""",
                    (now + LEASE, job, number, now),
                ).rowcount
                == 1
            )

    def finish(self, job, number, result):
        with self.connection(True) as db:
            now = time.time()
            status = "complete" if result else "failed"
            changed = db.execute(
                """UPDATE jobs SET status=?,finished=?,lease=NULL,gate=?,result=?,checksum=?
                    WHERE id=? AND attempt=? AND status='running' AND lease>?""",
                (
                    status,
                    now,
                    result["gate"] if result else "incomplete",
                    json.dumps(result) if result else None,
                    digest(result) if result else None,
                    job,
                    number,
                    now,
                ),
            ).rowcount
            if changed:
                db.execute(
                    "UPDATE attempts SET status=?,ended=? WHERE job=? AND number=?",
                    (status, now, job, number),
                )
            return bool(changed)

    def cancel(self, workspace, job):
        with self.connection(True) as db:
            now = time.time()
            changed = db.execute(
                """UPDATE jobs SET status='cancelled',lease=NULL,finished=?
                WHERE workspace=? AND id=? AND status IN ('queued','running')""",
                (now, workspace, job),
            ).rowcount
            if changed:
                db.execute(
                    "UPDATE attempts SET status='cancelled',ended=? WHERE job=? AND status='running'",
                    (now, job),
                )
            return bool(changed)

    def expire(self):
        with self.connection(True) as db:
            cutoff = time.time() - RETENTION
            db.execute(
                "DELETE FROM reviews WHERE job IN (SELECT id FROM jobs WHERE finished<=?)",
                (cutoff,),
            )
            db.execute(
                """UPDATE jobs SET status='expired',result=NULL,checksum=NULL,gate=NULL
                        WHERE finished<=? AND status!='expired'""",
                (cutoff,),
            )

    def jobs(self, workspace, job=None):
        with self.connection() as db:
            rows = db.execute(
                """SELECT *, (SELECT count(*) FROM reviews WHERE job=jobs.id) AS reviews
                FROM jobs WHERE workspace=? AND (? IS NULL OR id=?) ORDER BY created DESC LIMIT 100""",
                (workspace, job, job),
            ).fetchall()
        items = []
        for row in rows:
            item = {
                k: row[k]
                for k in (
                    "id",
                    "created",
                    "status",
                    "attempt",
                    "finished",
                    "gate",
                    "reviews",
                )
            }
            item.update(json.loads(row["config"]))
            if row["status"] == "complete":
                try:
                    result = json.loads(row["result"])
                    if (
                        digest(result) != row["checksum"]
                        or result["gate"] != row["gate"]
                    ):
                        raise ValueError
                except (ValueError, TypeError, KeyError):
                    item.update(status="damaged", gate="incomplete")
                else:
                    if job:
                        item["report"] = result
            items.append(item)
        return items

    def review(self, workspace, job, reviewer, label, reason, evidence):
        with self.connection(True) as db:
            rid = uuid4().hex
            inserted = db.execute(
                """INSERT INTO reviews SELECT ?,id,?,?,?,?,?,? FROM jobs
                WHERE id=? AND workspace=? AND status='complete'""",
                (
                    rid,
                    reviewer,
                    label,
                    reason,
                    "offline-v1",
                    evidence,
                    time.time(),
                    job,
                    workspace,
                ),
            ).rowcount
            return rid if inserted else None

    def reviews(self, workspace, job):
        with self.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    """SELECT reviews.* FROM reviews JOIN jobs ON jobs.id=reviews.job
                WHERE jobs.workspace=? AND jobs.id=? ORDER BY reviews.created DESC""",
                    (workspace, job),
                )
            ]
