"""Single-writer local history. Each finished attempt is one atomic checkpoint."""

import json
import sqlite3
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path


def digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def source_hash(*names):
    base = Path(__file__).parent
    return digest({name: (base / name).read_text(encoding="utf8") for name in names})


@contextmanager
def database(output):
    output.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(output / "runs.sqlite3")
    try:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,input_hash TEXT,verdict TEXT,trials TEXT);
        CREATE TABLE IF NOT EXISTS manifests(
          run_id TEXT PRIMARY KEY REFERENCES runs(id), config TEXT NOT NULL, hashes TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS attempts(
          id INTEGER PRIMARY KEY, run_id TEXT REFERENCES manifests(run_id),
          role TEXT NOT NULL, case_id TEXT NOT NULL, repeat INTEGER NOT NULL,
          status TEXT NOT NULL, started_at TEXT DEFAULT CURRENT_TIMESTAMP, finished_at TEXT);
        CREATE INDEX IF NOT EXISTS attempt_key ON attempts(run_id,role,case_id,repeat,id);
        CREATE TABLE IF NOT EXISTS observations(
          attempt_id INTEGER PRIMARY KEY REFERENCES attempts(id), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS observation_hashes(
          attempt_id INTEGER PRIMARY KEY REFERENCES observations(attempt_id), checksum TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS checks(
          attempt_id INTEGER REFERENCES attempts(id), seq INTEGER, payload TEXT NOT NULL,
          PRIMARY KEY(attempt_id,seq));
        """)
        yield db
    finally:
        db.close()


def register(db, run_id, config, hashes, input_hash):
    with db:
        db.execute("INSERT INTO runs VALUES (?,?,'running','[]')", (run_id, input_hash))
        db.execute(
            "INSERT INTO manifests(run_id,config,hashes) VALUES (?,?,?)",
            (run_id, json.dumps(config), json.dumps(hashes)),
        )


def manifest(db, run_id):
    row = db.execute(
        "SELECT config, hashes FROM manifests WHERE run_id=?", (run_id,)
    ).fetchone()
    if not row:
        raise ValueError("unknown run")
    return tuple(json.loads(item) for item in row)


def checkpoint(db, run_id, role, case_id, repeat, execute):
    key = (run_id, role, case_id, repeat)
    previous = db.execute(
        """SELECT id,status FROM attempts
        WHERE run_id=? AND role=? AND case_id=? AND repeat=? ORDER BY id DESC LIMIT 1""",
        key,
    ).fetchone()
    if previous and previous[1] in ("pass", "block"):
        try:
            return read_attempt(db, previous[0])
        except ValueError:
            # Retain the damaged attempt for diagnosis and collect fresh evidence.
            with db:
                db.execute(
                    "UPDATE attempts SET status='damaged' WHERE id=?", (previous[0],)
                )
    with db:
        if previous and previous[1] == "running":
            db.execute(
                "UPDATE attempts SET status='interrupted' WHERE id=?", (previous[0],)
            )
        attempt = db.execute(
            """INSERT INTO attempts(run_id,role,case_id,repeat,status)
            VALUES (?,?,?,?,'running')""",
            key,
        ).lastrowid
    row = execute()
    row.update(
        run_id=run_id, role=role, case_id=case_id, repeat=repeat, attempt_id=attempt
    )
    for event in row["events"]:
        event["id"] = f"{role}-{case_id}-{repeat}-{event['seq']}"
        event["parent"] = f"{role}-{case_id}-{repeat}"
    with db:
        db.execute("INSERT INTO observations VALUES (?,?)", (attempt, json.dumps(row)))
        db.execute(
            "INSERT INTO observation_hashes VALUES (?,?)", (attempt, digest(row))
        )
        db.executemany(
            "INSERT INTO checks VALUES (?,?,?)",
            [(attempt, i, json.dumps(c)) for i, c in enumerate(row["checks"], 1)],
        )
        db.execute(
            "UPDATE attempts SET status=?,finished_at=CURRENT_TIMESTAMP WHERE id=?",
            (row["gate"], attempt),
        )
    return row


def read_attempt(db, attempt):
    saved = db.execute(
        """SELECT payload,checksum FROM observations
           JOIN observation_hashes USING(attempt_id) WHERE attempt_id=?""",
        (attempt,),
    ).fetchone()
    if not saved:
        raise ValueError("missing observation")
    row = json.loads(saved[0])
    if digest(row) != saved[1]:
        raise ValueError("damaged observation")
    checks = [
        json.loads(c[0])
        for c in db.execute(
            "SELECT payload FROM checks WHERE attempt_id=? ORDER BY seq", (attempt,)
        )
    ]
    if not checks or checks != row["checks"]:
        raise ValueError("missing checks")
    return row


def latest(db, run_id):
    ids = db.execute(
        """SELECT max(id),case_id,repeat FROM attempts WHERE run_id=? AND role='candidate'
                   GROUP BY case_id,repeat""",
        (run_id,),
    )
    rows = []
    for attempt, case_id, repeat in ids:
        try:
            rows.append(read_attempt(db, attempt))
        except ValueError:
            rows.append(
                {
                    "run_id": run_id,
                    "role": "candidate",
                    "case_id": case_id,
                    "repeat": repeat,
                    "attempt_id": attempt,
                    "gate": "incomplete",
                    "issues": ["missing_saved_evidence"],
                    "events": [],
                    "observed": {},
                    "checks": [],
                }
            )
    return rows


def finish(db, run_id, decision, rows):
    with db:
        db.execute(
            "UPDATE runs SET verdict=?, trials=? WHERE id=?",
            (decision, json.dumps(rows), run_id),
        )
