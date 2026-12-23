"""Local review API. Configured accounts are scoped by server-side credentials."""

import argparse
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread
from typing import Literal
from uuid import uuid4

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic
from fastapi.staticfiles import StaticFiles
from pydantic import Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agentwatch.contracts import Contract
from agentwatch.web.store import Store
from agentwatch.web.worker import work

STATIC = Path(__file__).parent / "static"
LocalRole = Literal["owner", "operator", "viewer", "reviewer"]


class Account(Contract):
    workspace: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")
    role: LocalRole
    password: str = Field(min_length=12)


class Launch(Contract):
    pattern: Literal["AA", "AAA", "AAAA", "AAB", "ABA", "workflows"]
    candidate: Literal[
        "duplicate",
        "clean",
        "missing",
        "wrong-reply",
        "unauthorized",
        "wrong-channel",
        "exception",
        "timeout",
        "pinned",
    ]

    @model_validator(mode="after")
    def compatible(self):
        if (self.pattern == "workflows") != (self.candidate == "pinned"):
            raise ValueError("invalid suite")
        return self


class Review(Contract):
    label: Literal["pass", "fail", "insufficient"]
    reason: str = Field(min_length=3, max_length=500)
    evidence: str = Field(pattern=r"^E[1-9][0-9]{0,2}$")


def blind(item):
    report = item["report"]
    expected = report["expected"]
    if not expected:
        raise HTTPException(409, "Blind review requires a paired CRM run")
    row = report["rows"][1]
    return {
        "expected": expected,
        "pattern": item["pattern"],
        "reply": row["reply"],
        "effects": row["effects"],
        "events": [
            {"id": f"E{e['seq']}", "kind": e["kind"], "detail": e["detail"]}
            for e in row["events"]
        ],
    }


def create_app(root=Path(".agentwatch/web"), accounts=None, worker=True):
    store = Store(root)
    if accounts is not None:
        accounts = {user: Account.model_validate(a) for user, a in accounts.items()}

    @asynccontextmanager
    async def lifespan(app):
        stop = Event()
        thread = Thread(target=work, args=(store, stop), daemon=True)
        if worker:
            thread.start()
        try:
            yield
        finally:
            stop.set()
            if worker:
                thread.join(20)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    basic = HTTPBasic(auto_error=False)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method != "GET" and (
            request.headers.get("x-agentwatch") != "1"
            or request.headers.get("sec-fetch-site") == "cross-site"
        ):
            return JSONResponse({"detail": "Invalid origin"}, 403)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Request-ID": uuid4().hex,
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid request fields"}, 422)

    credentials_dependency = Depends(basic)

    def user(request: Request, credentials=credentials_dependency):
        if accounts is None:
            if not request.client or request.client.host not in ("127.0.0.1", "::1"):
                raise HTTPException(403)
            return ("local", "owner", "Local owner")
        if credentials:
            entry = accounts.get(credentials.username)
            if entry and secrets.compare_digest(
                entry.password.encode(), credentials.password.encode()
            ):
                return entry.workspace, entry.role, credentials.username
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})

    current_user = Depends(user)

    def require(identity, *roles):
        if identity[1] not in roles:
            raise HTTPException(403, "Insufficient permissions")

    def get(identity, job):
        rows = store.jobs(identity[0], job)
        if not rows:
            raise HTTPException(404, "Run unavailable")
        return rows[0]

    @app.get("/v1/session")
    def session(identity=current_user):
        return {"workspace": identity[0], "role": identity[1], "name": identity[2]}

    @app.get("/v1/runs")
    def runs(identity=current_user):
        items = store.jobs(identity[0])
        if identity[1] == "reviewer":
            return [
                {k: r[k] for k in ("id", "created", "status", "pattern", "reviews")}
                for r in items
                if r["status"] == "complete" and r["pattern"] != "workflows"
            ]
        return items

    @app.post("/v1/runs", status_code=202)
    def launch(
        body: Launch,
        identity=current_user,
        idempotency_key: str = Header(min_length=8, max_length=100),
    ):
        require(identity, "operator", "owner")
        try:
            return {
                "id": store.enqueue(identity[0], idempotency_key, body.model_dump())
            }
        except ValueError:
            raise HTTPException(
                409, "Key already used for another configuration"
            ) from None

    @app.get("/v1/runs/{job}")
    def detail(job: str, identity=current_user):
        require(identity, "operator", "owner", "viewer")
        item = get(identity, job)
        item["history"] = store.reviews(identity[0], job)
        return item

    @app.post("/v1/runs/{job}/cancel")
    def cancel(job: str, identity=current_user):
        require(identity, "owner", "operator")
        get(identity, job)
        if not store.cancel(identity[0], job):
            raise HTTPException(409, "Run has finished")
        return {"status": "cancelled"}

    @app.get("/v1/runs/{job}/blind")
    def evidence(job: str, identity=current_user):
        require(identity, "owner", "reviewer")
        item = get(identity, job)
        if "report" not in item:
            raise HTTPException(409, "Evidence unavailable")
        return blind(item)

    @app.post("/v1/runs/{job}/reviews", status_code=201)
    def submit(job: str, body: Review, identity=current_user):
        data = evidence(job, identity)
        if len(body.reason.strip()) < 3 or body.evidence not in {
            e["id"] for e in data["events"]
        }:
            raise HTTPException(422, "Provide a reason and a valid event")
        rid = store.review(
            identity[0],
            job,
            identity[2],
            body.label,
            body.reason.strip(),
            body.evidence,
        )
        if rid is None:
            raise HTTPException(409, "Evidence expired")
        return {"id": rid}

    @app.get("/v1/runs/{job}/report")
    def report(job: str, identity=current_user):
        require(identity, "owner", "operator", "viewer")
        item = get(identity, job)
        if "report" not in item:
            raise HTTPException(409, "Evidence unavailable")
        return JSONResponse(
            item["report"],
            headers={
                "Content-Disposition": f'attachment; filename="agentwatch-{job}.json"'
            },
        )

    app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app


def main():
    parser = argparse.ArgumentParser(
        description="Start the loopback AgentWatch review dashboard"
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--demo", action="store_true", help="Queue local synthetic cases once"
    )
    args = parser.parse_args()
    accounts = (
        json.loads(os.environ["AGENTWATCH_ACCOUNTS"])
        if "AGENTWATCH_ACCOUNTS" in os.environ
        else None
    )
    app = create_app(accounts=accounts)
    if args.demo and accounts is None:
        for pattern, candidate in [
            ("AA", "clean"),
            ("AAB", "duplicate"),
            ("AAA", "missing"),
            ("AAAA", "clean"),
            ("ABA", "duplicate"),
        ]:
            app.state.store.enqueue(
                "local",
                f"demo-{pattern}-{candidate}",
                {"pattern": pattern, "candidate": candidate},
            )
    uvicorn.run(app, host="127.0.0.1", port=args.port, proxy_headers=False)
