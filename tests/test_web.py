import asyncio
import json
import time
from threading import Event, Thread

import httpx
import pytest

from agentwatch.runner.local import FakeCRM
from agentwatch.web import worker
from agentwatch.web.app import create_app
from agentwatch.web.store import RETENTION, Store

CONFIG = {"pattern": "AA", "candidate": "duplicate"}
HEADERS = {"X-AgentWatch": "1", "Idempotency-Key": "fixture-123"}
PASSWORD = "fixture-only-12345"


@pytest.fixture
def app(tmp_path):
    accounts = {
        name: {
            "password": PASSWORD,
            "workspace": "second" if name == "other" else "first",
            "role": role,
        }
        for name, role in (
            ("alice", "owner"),
            ("other", "owner"),
            ("reader", "reviewer"),
            ("view", "viewer"),
            ("op", "operator"),
        )
    }
    return create_app(tmp_path, accounts, worker=False)


def api(app, method, url, user="alice", body=None, headers=HEADERS):
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            return await client.request(
                method, "/v1/" + url, auth=(user, PASSWORD), json=body, headers=headers
            )

    return asyncio.run(send())


def test_scoped_jobs_retries_and_cancel(app):
    assert api(app, "GET", "session", "unknown").status_code == 401
    for who in ("view", "reader"):
        assert api(app, "POST", "runs", who, CONFIG).status_code == 403
    assert api(app, "POST", "runs", body=CONFIG, headers={}).status_code == 403
    bad = api(app, "POST", "runs", body={**CONFIG, "workspace": "SECRET_MARKER"})
    assert bad.status_code == 422 and "SECRET_MARKER" not in bad.text
    launch = api(app, "POST", "runs", "op", CONFIG)
    assert launch.status_code == 202
    job = launch.json()["id"]
    assert api(app, "POST", "runs", body=CONFIG).json()["id"] == job
    assert (
        api(app, "POST", "runs", body={**CONFIG, "candidate": "clean"}).status_code
        == 409
    )
    assert api(app, "GET", "runs", "other").json() == []
    for suffix in ("", "/report", "/blind"):
        assert api(app, "GET", f"runs/{job}" + suffix, "other").status_code == 404
    assert api(app, "POST", f"runs/{job}/cancel", "other").status_code == 404
    assert api(app, "POST", f"runs/{job}/cancel").status_code == 200
    assert app.state.store.claim() is None


def test_blind_history_and_expiration(app):
    store = app.state.store
    job = store.enqueue("first", "duplicate", CONFIG)
    _, number, config = store.claim()
    assert store.finish(job, number, worker.execute(config, Event()))
    path = "runs/" + job
    assert api(app, "GET", path, "reader").status_code == 403
    assert api(app, "GET", path + "/report", "reader").status_code == 403
    view = api(app, "GET", path + "/blind", "reader")
    assert view.status_code == 200
    for key in (
        "candidate",
        "duplicate",
        "baseline",
        "gate",
        "issues",
        "checks",
        "variant",
    ):
        assert (
            key not in view.text and key not in api(app, "GET", "runs", "reader").text
        )
    assert view.json()["events"][6]["detail"] == "lead-2"
    review = {"reason": "Second lead stored.", "label": "fail", "evidence": "E7"}
    assert api(app, "POST", path + "/reviews", "other", review).status_code == 404
    assert (
        api(
            app, "POST", path + "/reviews", "reader", {**review, "evidence": "E51"}
        ).status_code
        == 422
    )
    assert api(app, "POST", path + "/reviews", "view", review).status_code == 403
    for label in ("fail", "insufficient"):
        assert (
            api(
                app, "POST", path + "/reviews", "reader", {**review, "label": label}
            ).status_code
            == 201
        )
    result = api(app, "GET", path).json()
    assert result["gate"] == "block"
    assert [r["label"] for r in result["history"]] == ["insufficient", "fail"]
    assert "Second lead stored" not in api(app, "GET", path + "/report").text
    with store.connection(True) as db:
        db.execute("UPDATE jobs SET finished=?", (time.time() - RETENTION - 1,))
    store.expire()
    assert api(app, "GET", path + "/report").status_code == 409
    assert api(app, "GET", path).json()["history"] == []
    with store.connection() as db:
        assert db.execute("SELECT result FROM jobs").fetchone()[0] is None


def test_cancel_and_corruption(tmp_path):
    store = Store(tmp_path)
    job = store.enqueue("a", "example", CONFIG)
    store.claim()
    assert store.cancel("a", job)
    assert not store.renew(job, 1)
    assert not store.finish(job, 1, {"gate": "pass"})
    assert store.jobs("a", job)[0]["status"] == "cancelled"
    job = store.enqueue("a", "other", CONFIG)
    store.claim()
    store.finish(job, 1, {"gate": "block"})
    with store.connection(True) as db:
        db.execute(
            "UPDATE jobs SET result=? WHERE id=?", (json.dumps({"gate": "pass"}), job)
        )
    assert store.jobs("a", job)[0]["gate"] == "incomplete"


def test_stop_worker_during_trial_and_retry(tmp_path, monkeypatch):
    store = Store(tmp_path)
    job = store.enqueue("a", "trial", CONFIG)
    started = Event()
    stop = Event()
    original = FakeCRM.call

    def interrupt_after_write(crm, tool, event):
        record = original(crm, tool, event)
        if record == "lead-1":
            stop.set()
            started.set()
        return record

    monkeypatch.setattr(FakeCRM, "call", interrupt_after_write)
    thread = Thread(target=worker.work, args=(store, stop), daemon=True)
    thread.start()
    assert started.wait(10)
    thread.join(6)
    assert not thread.is_alive()
    monkeypatch.setattr(FakeCRM, "call", original)
    assert store.jobs("a", job)[0]["status"] == "running"
    with store.connection(True) as db:
        db.execute("UPDATE jobs SET lease=? WHERE id=?", (time.time() - 1, job))
    retry = Store(tmp_path)
    assert not store.finish(job, 1, {"gate": "pass"})
    assert retry.claim() == (job, 2, CONFIG)
    assert retry.renew(job, 2)
    assert retry.finish(job, 2, worker.execute(CONFIG, Event()))
    assert not store.finish(job, 1, {"gate": "pass"})
    assert retry.jobs("a", job)[0]["gate"] == "block"
    with retry.connection() as db:
        assert [
            r[0] for r in db.execute("SELECT status FROM attempts ORDER BY number")
        ] == ["expired", "complete"]


def test_missing_snapshot_and_redaction():
    for variant in ("missing", "wrong-reply"):
        data = worker.execute({**CONFIG, "candidate": variant}, Event())
        assert "SECRET_MARKER" not in json.dumps(data)
        assert data["gate"] == ("incomplete" if variant == "missing" else "block")
        if variant == "missing":
            assert data["rows"][1]["effects"] is None
