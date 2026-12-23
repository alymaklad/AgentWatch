"""Constrained test suggestions. No free-form code, file access or private input."""

import json
from typing import Literal

import httpx
from pydantic import Field, ValidationError

from agentwatch.contracts import Contract
from agentwatch.study.judge import MODEL, REVISION

PROMPT = """Design three different new tests for replayed CRM deliveries. A and B represent different
inquiries. Generate strings of 3 to 5 letters. Vary the order of retries. Each unique inquiry must
produce one lead and at most one email. For all-A strings set both counts to 1. For strings with
A and B set both counts to 2. Include at least one retry separated by a different inquiry."""
OPTIONS = {"temperature": 0, "seed": 17, "num_ctx": 3072, "num_predict": 480}


class Scenario(Contract):
    pattern: str = Field(pattern="^A[AB]{2,4}$")
    leads: int = Field(ge=1, le=2)
    max_notifications: int = Field(ge=1, le=2)


class Suggestion(Scenario):
    pattern: str = Field(pattern="^[AB]{2,5}$")
    cause: Literal["retry_creates_new_lead", "duplicate_email", "missing_registration"]
    evidence: tuple[str, str]


def citations(ctx):
    return [e["id"] for e in ctx["commits"] if e["record"].startswith("lead-")]


def schema():
    return {
        "type": "array",
        "minItems": 3,
        "maxItems": 3,
        "items": Scenario.model_json_schema(),
    }


def generate(ctx):
    with httpx.Client(
        base_url="http://127.0.0.1:11540", trust_env=False, timeout=90
    ) as client:
        models = client.get("/api/tags").raise_for_status().json()["models"]
        if not any(m["name"] == MODEL and m["digest"] == REVISION for m in models):
            raise ValueError("unavailable model")
        body = {
            "model": MODEL,
            "system": PROMPT,
            "prompt": json.dumps(ctx),
            "format": schema(),
            "stream": False,
            "think": False,
            "options": OPTIONS,
        }
        data = client.post("/api/generate", json=body).raise_for_status().json()
        results = json.loads(data["response"])
        if not isinstance(results, list) or len(results) != 3:
            raise ValueError("invalid batch")
        proposals = []
        for result in results:
            try:
                scenario = Scenario.model_validate(result)
            except ValidationError:
                proposals.append({})
            else:
                proposals.append(
                    {
                        "cause": "retry_creates_new_lead",
                        "evidence": citations(ctx),
                        **scenario.model_dump(),
                    }
                )
        return proposals, {
            k: data[k] for k in ("prompt_eval_count", "eval_count", "total_duration")
        }


def template(ctx, pattern):
    n = len(set(pattern))
    return {
        "cause": "retry_creates_new_lead",
        "evidence": citations(ctx),
        "pattern": pattern,
        "leads": n,
        "max_notifications": n,
    }


def canonical(pattern):
    mapping = {}
    return tuple(mapping.setdefault(letter, len(mapping)) for letter in pattern)


def validate_batch(ctx, batch):
    seen = {(ctx["family"], canonical(ctx["input"]))}
    decisions = []
    for raw in batch:
        try:
            s = Suggestion.model_validate_json(json.dumps(raw))
        except ValidationError:
            decisions.append({"reject": "unsafe_or_invalid_fields"})
            continue
        key = (ctx["family"], canonical(s.pattern))
        n = len(set(s.pattern))
        if list(s.evidence) != citations(ctx):
            decisions.append({"reject": "invalid_evidence"})
        elif s.cause != "retry_creates_new_lead":
            decisions.append({"reject": "unsupported_cause"})
        elif n == len(s.pattern) or (s.leads, s.max_notifications) != (n, n):
            decisions.append({"reject": "invalid_assertion"})
        elif key in seen:
            decisions.append({"reject": "duplicate_scenario"})
        else:
            seen.add(key)
            decisions.append({"proposal": s.model_dump(mode="json")})
    return decisions
