import json

import pytest

from agentwatch import history
from agentwatch.compare import pair
from agentwatch.runner import suite


def row(key, verdict, *issues):
    return {"case_id": "crm", "repeat": key, "gate": verdict, "issues": list(issues)}


def test_pair_order_all_outcomes_and_precedence():
    left = [row(1, "pass"), row(2, "pass"), row(3, "block"), row(4, "block")]
    right = [
        row(4, "block", "duplicate"),
        row(3, "pass"),
        row(2, "block", "wrong_channel"),
        row(1, "pass"),
    ]
    verdict, pairs = pair(left, right)
    assert verdict == "block"
    assert [p["change"] for p in pairs] == [
        "stable_pass",
        "regression",
        "recovery",
        "persistent_failure",
    ]
    verdict, pairs = pair(left, right + [row(5, "pass")], required=[("crm", 6)])
    assert verdict == "incomplete"
    assert pairs[4]["change"] == pairs[5]["change"] == "unpaired"
    assert pairs[1]["reasons"] == ["candidate wrong_channel"]
    verdict, pairs = pair(
        [row(1, "pass")], [row(1, "incomplete", "wrong_channel", "snapshot_missing")]
    )
    assert verdict == "incomplete" and len(pairs[0]["reasons"]) == 2
    with pytest.raises(ValueError):
        pair(left + left, right)


def config(variant="clean", repeat=1):
    return {
        "mode": "crm",
        "case": "fixtures/crm/duplicate.json",
        "candidate": variant,
        "repeat": repeat,
    }


def run_id(output):
    with history.database(output) as db:
        return db.execute(
            "SELECT run_id FROM manifests ORDER BY rowid DESC LIMIT 1"
        ).fetchone()[0]


def test_interrupted_resume_and_missing_both_sides(tmp_path, monkeypatch):
    original = suite.crm_row

    def interrupt(case, variant, seed):
        if seed == 18:
            raise KeyboardInterrupt
        return original(case, variant, seed)

    monkeypatch.setattr(suite, "crm_row", interrupt)
    with pytest.raises(KeyboardInterrupt):
        suite.execute_suite(tmp_path, config(repeat=2))
    rid = run_id(tmp_path)
    assert suite.compare_saved(tmp_path, [rid, rid]) == 2
    monkeypatch.setattr(suite, "crm_row", original)
    assert suite.execute_suite(tmp_path, resume=rid) == 0
    assert suite.execute_suite(tmp_path, resume=rid) == 0
    with history.database(tmp_path) as db:
        assert db.execute("SELECT status FROM attempts ORDER BY id").fetchall() == [
            ("pass",),
            ("pass",),
            ("interrupted",),
            ("pass",),
            ("pass",),
        ]
        assert db.execute("SELECT count(*) FROM observations").fetchone() == (4,)
        assert db.execute("SELECT count(*) FROM checks").fetchone() == (20,)


def test_saved_regression_recovery_and_missing_checks(tmp_path):
    assert suite.execute_suite(tmp_path, config()) == 0
    clean = run_id(tmp_path)
    assert suite.execute_suite(tmp_path, config("duplicate")) == 1
    bad = run_id(tmp_path)
    assert suite.compare_saved(tmp_path, [clean, bad]) == 1
    assert suite.compare_saved(tmp_path, [bad, clean]) == 0
    with history.database(tmp_path) as db, db:
        db.execute("DELETE FROM checks WHERE attempt_id=(SELECT max(id) FROM attempts)")
    assert suite.compare_saved(tmp_path, [clean, bad]) == 2


def test_incomplete_retried_and_hash_mismatch_refused(tmp_path):
    assert suite.execute_suite(tmp_path, config("missing")) == 2
    rid = run_id(tmp_path)
    assert suite.execute_suite(tmp_path, resume=rid) == 2
    with history.database(tmp_path) as db, db:
        assert db.execute("SELECT count(*) FROM attempts").fetchone() == (3,)
        _, hashes = history.manifest(db, rid)
        for key in ("target", "fixture", "suite", "policy", "evaluator"):
            db.execute(
                "UPDATE manifests SET hashes=?",
                (json.dumps({**hashes, key: "changed"}),),
            )
            db.commit()
            with pytest.raises(ValueError, match="incompatible resume"):
                suite.execute_suite(tmp_path, resume=rid)


def test_legacy_history_survives(tmp_path):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(tmp_path / "runs.sqlite3")) as db, db:
        db.execute(
            "CREATE TABLE runs(id TEXT PRIMARY KEY,input_hash TEXT,verdict TEXT,trials TEXT)"
        )
        db.execute("INSERT INTO runs VALUES ('legacy','abc','pass','[]')")
    with history.database(tmp_path) as db:
        assert db.execute("SELECT verdict FROM runs WHERE id='legacy'").fetchone() == (
            "pass",
        )
        with pytest.raises(ValueError, match="unknown run"):
            history.manifest(db, "legacy")


def test_damaged_observation_is_never_reused(tmp_path):
    assert suite.execute_suite(tmp_path, config()) == 0
    rid = run_id(tmp_path)
    with history.database(tmp_path) as db, db:
        db.execute("UPDATE observations SET payload='{}' WHERE attempt_id=2")
    assert suite.compare_saved(tmp_path, [rid, rid]) == 2
    assert suite.execute_suite(tmp_path, resume=rid) == 0
    with history.database(tmp_path) as db:
        assert db.execute("SELECT status FROM attempts ORDER BY id").fetchall() == [
            ("pass",),
            ("damaged",),
            ("pass",),
        ]
