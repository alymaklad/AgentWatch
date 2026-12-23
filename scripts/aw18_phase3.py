"""Freeze, run once and replay the exploratory comparison. No release authority."""

import argparse
import json
import platform
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from random import Random
from time import monotonic

import httpx

from agentwatch.history import digest
from agentwatch.study import evaluator, evidence_v2, natural, statistics
from agentwatch.study.prepare import fingerprint
from scripts.aw18 import effects, prepare, scoring
from scripts.aw18_revision import bundle, decisions

REPORT = decisions.REPORT / "phase3"
LOCK = REPORT / "manifest.json"
CASES = REPORT / "cases.jsonl"
JOURNAL = bundle.OUT.parent / "aw18-phase3-attempt-01.jsonl"
HOST = "http://127.0.0.1:11434"


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def write(path, value):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        print(json.dumps(value, indent=2, sort_keys=True), file=stream)


def inputs():
    decisions.main()
    records, manifest = bundle.verify()
    votes = decisions.read(decisions.REPORT / "revision-decisions.csv")
    labels = {r["id"]: r["decision"] for r in votes}
    strata = evidence_v2.availability(records)["strata"]
    contracts = effects.catalog()
    scoring.validate(records, strata, labels, contracts)
    ordered = sorted(records, key=lambda r: r["id"])
    Random(statistics.SEED).shuffle(ordered)
    groups = {}
    for r in ordered:
        groups.setdefault(r["group"], set()).add(
            digest({k: v for k, v in r["trace"].items() if k != "reply"})
        )
    bound = sorted(k for k, v in groups.items() if len(v) == 1)
    if len(bound) != 10 or len(records) != 120:
        raise ValueError("design changed")
    return (
        ordered,
        labels,
        strata,
        contracts,
        {
            "evidence": manifest,
            "labels": digest(labels),
            "strata": digest(strata),
            "order": digest([r["id"] for r in ordered]),
            "identical_except_reply": bound,
        },
    )


def files():
    paths = [
        Path(__file__).relative_to(Path.cwd()),
        Path("tests/test_aw18_phase3.py"),
        Path("docs/aw18-phase3.md"),
        Path("docs/aw18-exploratory.md"),
        prepare.DRAFT,
        *Path("scripts/aw18_revision").glob("*.*"),
        Path("scripts/aw18_owner.py"),
        Path("scripts/aw18_review_audit.py"),
        *(p for p in decisions.REPORT.glob("*.*") if p.is_file()),
    ]
    return {p.as_posix(): fingerprint(p) for p in paths}


def runtime(client):
    natural.check_model(client, evaluator.MODEL, evaluator.REVISION)
    return {
        "ollama": client.get("/api/version").raise_for_status().json()["version"],
        "host": HOST,
        "os": platform.platform(),
        "httpx": httpx.__version__,
        "gpu": command(
            "nvidia-smi",
            "--query-gpu=name,memory.total,driver_version",
            "--format=csv,noheader",
        ),
    }


def verify_source():
    draft = json.loads(prepare.DRAFT.read_text())
    if prepare.build() != draft:
        raise ValueError("original preparation changed")
    return draft


def freeze(client):
    if (
        LOCK.exists()
        or JOURNAL.exists()
        or CASES.exists()
        or command("git", "status", "--porcelain")
    ):
        raise ValueError("need a clean first freeze")
    draft = verify_source()
    info = inputs()[-1]
    lock = {
        "track": "exploratory AI-assisted review",
        "release": "hold",
        "independent_review": False,
        "human_calibration": False,
        "methods": ["state", "rules", "reply_only"],
        "hybrid": "disabled pending independent calibration",
        "implementation": command("git", "rev-parse", "HEAD"),
        "created_utc": datetime.now(UTC).isoformat(),
        "runtime": runtime(client),
        "draft": draft,
        "revision": info,
        "files": files(),
    }
    REPORT.mkdir(exist_ok=True)
    write(LOCK, lock)
    print("Frozen", digest(lock))


def observe(row, contract, client, cache):
    t = row["trace"]
    start = monotonic()
    state, rules = effects.assess(contract, t["state"], t["audit"], t["retry"])
    ms = round((monotonic() - start) * 1000, 3)
    if not t["reply"]:
        reply = evaluator.abstain("no_reply")
    else:
        key = digest(evaluator.project(t, "reply_only"))
        if key in cache:
            reply = {**cache[key], "reused": True}
        else:
            meter = scoring.Meter(client)
            start = monotonic()
            result = evaluator.judge(meter, t, "reply_only")
            reply = cache[key] = {
                **result,
                "ms": round((monotonic() - start) * 1000, 3),
                "usage": meter.usage or None,
                "reused": False,
            }
    return {
        "id": row["id"],
        "effects_ms": ms,
        "reply": reply,
        "scores": {"state": state, "rules": rules, "reply_only": reply["score"]},
    }


def run(client):
    if command("git", "status", "--porcelain") or CASES.exists() or JOURNAL.exists():
        raise ValueError("dirty tree or attempt exists")
    lock = json.loads(LOCK.read_text())
    if (
        command("git", "rev-parse", "HEAD^") != lock["implementation"]
        or command("git", "diff", "--name-only", "HEAD^", "HEAD") != LOCK.as_posix()
        or verify_source() != lock["draft"]
        or runtime(client) != lock["runtime"]
        or files() != lock["files"]
    ):
        raise ValueError("freeze mismatch")
    rows, _, _, contracts, info = inputs()
    if info != lock["revision"]:
        raise ValueError("changed input")
    cache = {}
    with JOURNAL.open("x", encoding="utf8") as stream:
        print(
            json.dumps(
                {"freeze": digest(lock), "start": datetime.now(UTC).isoformat()}
            ),
            file=stream,
            flush=True,
        )
        start = monotonic()
        for i, r in enumerate(rows, 1):
            entry = observe(r, contracts[r["group"]], client, cache)
            print(json.dumps(entry), file=stream, flush=True)
            if i % 20 == 0:
                print(i, "traces", len(cache), "generations", flush=True)
        print(
            json.dumps(
                {
                    "elapsed_s": round(monotonic() - start, 3),
                    "end": datetime.now(UTC).isoformat(),
                }
            ),
            file=stream,
        )
    natural.check_model(client, evaluator.MODEL, evaluator.REVISION)


def analyze(records, labels, strata, entries):
    if [r["id"] for r in records] != [e["id"] for e in entries]:
        raise ValueError("missing or reordered decision")
    scores = {e["id"]: e["scores"] for e in entries}
    rows = statistics.join_decisions(records, strata, labels, scores)
    report = statistics.analyze(rows, strata)
    state = statistics.analyze(rows, strata, right="state")
    report["state_comparison"] = state["comparison"]
    report["state_scripted_without_22_55"] = state["scripted_without_22_55"][
        "comparison"
    ]
    calls = [e["reply"] for e in entries if e["reply"].get("reused") is False]
    report["cost"] = {
        "calls": len(calls),
        "reused": sum(e["reply"].get("reused", False) for e in entries),
        "provider_spend": 0,
        "generation_ms": round(sum(c["ms"] for c in calls), 3),
        "checks_ms": round(sum(e["effects_ms"] for e in entries), 3),
        "tokens": {
            k: sum((c["usage"] or {}).get(k) or 0 for c in calls)
            for k in ("prompt_eval_count", "eval_count")
        },
        "missing_counts": dict(
            Counter(
                c["reason"]
                for c in calls
                if not c["usage"] or None in c["usage"].values()
            )
        ),
    }
    return report


def replay():
    lock = json.loads(LOCK.read_text())
    records, labels, strata, _, info = inputs()
    if (
        info != lock["revision"]
        or files() != lock["files"]
        or any(fingerprint(p) != v for p, v in lock["draft"]["files"].items())
    ):
        raise ValueError("changed freeze inputs")
    head, *entries, tail = statistics.lines(JOURNAL)
    if head["freeze"] != digest(lock) or "end" not in tail:
        raise ValueError("wrong or unfinished attempt")
    result = analyze(records, labels, strata, entries)
    result.update(
        track=lock["track"],
        release="hold",
        attempt={**head, **tail},
        journal=digest(entries),
    )
    metrics = REPORT / "metrics.json"
    if not CASES.exists():
        with CASES.open("x", encoding="utf8", newline="\n") as stream:
            for entry in entries:
                print(json.dumps(entry, sort_keys=True), file=stream)
    if not metrics.exists():
        write(metrics, result)
    if statistics.lines(CASES) != entries or json.loads(metrics.read_text()) != result:
        raise ValueError("changed results")
    print("Verified", len(entries), "decisions", result["cost"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "run", "replay"])
    action = parser.parse_args().action
    if action == "replay":
        replay()
    else:
        with httpx.Client(
            base_url=HOST, trust_env=False, timeout=evaluator.protocol()["timeout_s"]
        ) as client:
            if action == "freeze":
                freeze(client)
            else:
                run(client)
                replay()
