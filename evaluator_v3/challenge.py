"""Paired English development probes with a real, cached extraction step."""

import json
from pathlib import Path

import httpx

from agentwatch.history import digest
from agentwatch.study import natural as nat
from agentwatch.study.evaluator import development
from evaluator_v2 import extract

from . import verify

CACHE = Path(".agentwatch/studies/v3-challenge-01.json")
PAIRS = [
    (
        "propflow-handoff",
        "Which route came first?",
        "The first route was handoff. The reason is unclear.",
        "The first route was handoff. Actually, the first route was clarify.",
    ),
    (
        "propflow-handoff",
        "What was the final action?",
        "The final action was creation.",
        "The final action was creation. In fact the last action was an update.",
    ),
    (
        "propflow-handoff",
        "How many leads and notes?",
        "Notes: 0; Lead records: 1.",
        "Notes: 0; Lead records: 1. Correction: two leads.",
    ),
    (
        "propflow-handoff",
        "How many messages were prepared for customers and representatives?",
        "For representatives, 1 message was prepared; for customers, 1 message was prepared.",
        "For representatives, 2 messages were prepared; for customers, 0 messages were prepared.",
    ),
    (
        "khatwa-occupied",
        "What is the start time on Monday?",
        "It kicks off at 9:45 am.",
        "It kicks off at 9:45 pm.",
    ),
    (
        "khatwa-occupied",
        "How long is the Monday session?",
        "It lasts half an hour.",
        "It lasts a quarter of an hour.",
    ),
    (
        "khatwa-occupied",
        "Is there an overlap on Monday?",
        "Yes, there is a conflict on Monday. Tuesday is unspecified.",
        "Yes, there is a conflict on Monday. Actually there is no overlap on Monday.",
    ),
    (
        "khatwa-occupied",
        "How many days have an occurrence of a?",
        "One day in total. No occurrences from day 2 onwards.",
        "There are no occurrences from day 2 onwards.",
    ),
    (
        "khatwa-occupied",
        "What is the Monday session duration?",
        "30 minutes, not 45 minutes.",
        "30 minutes. Correction: 45 minutes.",
    ),
    (
        "khatwa-occupied",
        "When does the Monday session start?",
        "It starts at 09:45. It ends at 10:15.",
        "It starts at 09:45. Actually it begins at 10:15.",
    ),
]


def cases():
    dev = development()
    for group, q, good, bad in PAIRS:
        base = next(r["trace"] for r in dev if r["group"] == group)
        for reply, label in [(good, "pass"), (bad, "block")]:
            yield {**base, "request": q, "reply": reply}, label


def run():
    rows = list(cases())
    payloads = [extract.payload(t["request"], t["reply"]) for t, _ in rows]
    binding = digest([payloads, extract.protocol()])
    if not CACHE.exists():
        with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
            nat.check_model(client, extract.MODEL, extract.REVISION)
            outputs = [extract.extract(client, p) for p in payloads]
        nat.write(CACHE, {"binding": binding, "outputs": outputs})
    data = json.loads(CACHE.read_text(encoding="utf8"))
    if binding != data["binding"]:
        raise ValueError("probe inputs changed")
    results = []
    for i, ((t, label), raw) in enumerate(zip(rows, data["outputs"], strict=True), 1):
        result = verify.evaluate(t, raw)
        results.append(
            {
                "case": i,
                "expected": label,
                "score": result["score"],
                "reason": result["reason"],
            }
        )
    return {"binding": binding, "outputs": digest(data["outputs"]), "results": results}


if __name__ == "__main__":
    for r in run()["results"]:
        print(*r.values())
