"""Execute only catalogued fixtures. A cancelled job cannot publish further results."""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agentwatch.compare import pair
from agentwatch.evaluators.state import gate
from agentwatch.runner.suite import prepare

CATALOG = {
    "AA": "fixtures/crm/duplicate.json",
    **{
        p: f"fixtures/crm/reviewed/crm-replay-{p.lower()}.json"
        for p in ("AAA", "AAB", "ABA", "AAAA")
    },
}


def execute(config, stopped):
    pattern = config["pattern"]
    if pattern == "workflows":
        settings = {"mode": "workflows", "repeat": 1}
        expected = None
    else:
        path = CATALOG[pattern]
        settings = {
            "mode": "crm",
            "case": path,
            "candidate": config["candidate"],
            "repeat": 1,
            "seconds": 5,
        }
        expected = json.loads(Path(path).read_text(encoding="utf8"))[
            "private_expectations"
        ]
    jobs, meta, hashes = prepare(settings)
    rows = []
    for role, case_id, n, invoke in jobs:
        if stopped.is_set():
            return None
        row = invoke()
        row.update(role=role, case_id=case_id, repeat=n)
        for event in row["events"]:
            event["id"] = f"{role}-{case_id}-{n}-{event['seq']}"
        rows.append(row)
    if expected:
        verdict, pairs = pair(rows[:1], rows[1:])
    else:
        verdict, pairs = gate([r["gate"] for r in rows]), []
    return {
        "gate": verdict,
        "rows": rows,
        "expected": expected,
        "pairs": pairs,
        "hashes": hashes,
        "provider_delta_usd": 0 if expected else None,
        "input_hash": meta["input_hash"],
    }


def work(store, stop):
    from threading import Event

    next_cleanup = 0
    with ThreadPoolExecutor(max_workers=1) as executor:
        while not stop.is_set():
            if time.monotonic() >= next_cleanup:
                store.expire()
                next_cleanup = time.monotonic() + 60
            claim = store.claim()
            if not claim:
                stop.wait(0.35)
                continue
            job, number, config = claim
            cancelled = Event()
            future = executor.submit(execute, config, cancelled)
            while not future.done():
                if stop.wait(0.4) or not store.renew(job, number):
                    cancelled.set()
                    break
            if cancelled.is_set():
                if not stop.is_set():
                    from concurrent.futures import wait

                    wait([future])
                continue
            try:
                result = future.result()
            except Exception:  # noqa: BLE001 - raw worker messages may contain private data
                logging.getLogger(__name__).error("Evaluation failed for %s", job)
                result = None
            store.finish(job, number, result)
