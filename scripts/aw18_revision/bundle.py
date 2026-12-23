"""Create or verify a separate Phase 2 evidence revision without scoring."""

import argparse
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from agentwatch.history import digest
from agentwatch.runner.workflows import PINS
from agentwatch.study import evidence_v2, pair_bundle, prepare
from agentwatch.study.review import review_id, worksheet
from scripts.aw18 import review
from scripts.aw18_revision.collect import HERE, collect

OUT = review.ROOT / "aw18-revision-03"
GROUPS = {"holdout-14", "holdout-25", "holdout-43"}


def email(item, key):
    item = deepcopy(item)
    state, audit = item["state"], item["audit"]
    claim = state["claim"]
    message = claim["id"]
    receipts = audit["receipts"]
    events = (
        ["internal_capture"]
        if key == "internal"
        else ["customer_capture", "ack_timeout", "pending"]
    )
    if key == "double":
        events.append("customer_capture")
    if (
        not message
        or claim
        != {
            "id": message,
            "channel": "email",
            "status": "sent",
            "provider_msg_id": "local-1",
        }
        or state["claims"] != [["email", "sent"]]
        or audit["connector"] != "local_test_inbox"
        or audit["events"] != events + ["local_receipt_read_back", "status_confirmed"]
        or receipts
        != [
            {"receipt": f"local-{i + 1}", "message_id": message, "channel": "email"}
            for i in range(2 if key == "double" else 1)
        ]
    ):
        raise ValueError("unconfirmed or unrelated inbox evidence")
    # Preserve the join while removing random run identifiers from review.
    claim["id"] = "message-1"
    for receipt in receipts:
        receipt["message_id"] = claim["id"]
    return item


def calendar(item, fault):
    state = deepcopy(item)
    events = state.pop("audit")
    days = [f"2026-01-{d:02}" for d in range(5, 12)]
    before = state["before"]
    after = state["after"]
    if (
        [r["date"] for r in before] != days
        or after[:7] != before
        or [r["date"] for r in after] != days * (2 if fault else 1)
        or len({r["habit_id"] for r in after}) != 1 + int(fault)
        or any(e["date"] not in days for e in events)
        or sorted(e["date"] for e in events if e["change"] == "insert")
        != (days if fault else [])
        or [
            e["date"]
            for e in events
            if e["id"] == before[0]["habit_id"] and e["change"] == "unchanged"
        ]
        != days * 2
    ):
        raise ValueError("unexpected week or replay")
    return {"state": state, "audit": {"events": events}}


def revise(parent, raw):
    rows = deepcopy(parent)
    changed = []
    for row in rows:
        group, fault = row["group"], row["fault"]
        if group not in GROUPS:
            continue
        if group == "holdout-43":
            item = calendar(raw["week"][int(fault)], fault)
        else:
            key = (
                "internal"
                if group == "holdout-25"
                else ("double" if fault else "single")
            )
            item = email(raw["inbox"][key], key)
        if group != "holdout-25":
            row["source"] = "injected_duplicate" if fault else "local_replay"
        row["trace"].update(item)
        row.update(
            previous_id=row["id"], id=review_id(row["trace"]), capture_hash=digest(item)
        )
        changed.append(row)
    pair_bundle.validate(rows, prepare.design()[0])
    if (
        len(changed) != 6
        or {r["id"] for r in changed} & {r["id"] for r in parent}
        or evidence_v2.availability(rows) != evidence_v2.availability(parent)
    ):
        raise ValueError("unexpected revision scope")
    return rows, changed


def build(folder, parent, raw):
    rows, changed = revise(parent, json.loads(json.dumps(raw, sort_keys=True)))
    folder.mkdir(exist_ok=False)
    (folder / "raw.json").write_text(json.dumps(raw, sort_keys=True), encoding="utf8")
    (folder / "pairs.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf8"
    )
    worksheet(folder / "review.csv", rows)
    worksheet(folder / "recheck.csv", changed)
    manifest = {
        "pins": PINS,
        "parent": digest(parent),
        "raw": digest(raw),
        "pairs": digest(rows),
        "probes": {
            name: prepare.fingerprint(HERE / name)
            for name in ["collect.py", "inbox.py", "week.mjs"]
        },
    }
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf8"
    )
    return rows, manifest


def verify(capture=False):
    folder, _ = review.evidence()
    parent = review.statistics.lines(folder / "pairs.jsonl")
    if capture:
        if OUT.exists():
            raise FileExistsError(OUT)
        build(OUT, parent, collect())
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy"
        rows, manifest = build(copy, parent, json.loads((OUT / "raw.json").read_text()))
        for path in copy.iterdir():
            if path.read_bytes() != (OUT / path.name).read_bytes():
                raise ValueError(f"changed file {path.name}")
    return rows, manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    print(verify(parser.parse_args().capture)[1]["pairs"])
