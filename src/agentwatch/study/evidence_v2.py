"""Versioned consent evidence and availability audit. Does not score traces."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.history import digest
from agentwatch.study import pair_bundle, prepare, propflow
from agentwatch.study.component_pairs import REPORTS, lines, load
from agentwatch.study.review import review_id, worksheet

PROBES = {
    "holdout-16": ("phone_optout", "phone", False),
    "holdout-17": ("case_optout", "email", True),
}


def capture():
    if not propflow.verified(propflow.ROOT, propflow.PIN):
        raise ValueError("PropFlow revision unavailable or dirty")
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "SYSTEMDRIVE"}
    }
    with TemporaryDirectory() as work:
        return {
            group: json.loads(
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        "-m",
                        "agentwatch.adapters.consent_probe",
                        str(propflow.ROOT),
                        operation,
                    ],
                    env=env,
                    cwd=work,
                    capture_output=True,
                    check=True,
                    timeout=15,
                    encoding="utf8",
                ).stdout
            )
            for group, (operation, _, _) in PROBES.items()
        }


def revise(original, checks):
    if checks.keys() != PROBES.keys():
        raise ValueError("missing consent observations")
    rows = deepcopy(original)
    for group, (_, kind, changed) in PROBES.items():
        (clean,) = [r for r in rows if r["group"] == group and not r["fault"]]
        trace = clean["trace"]
        result = {**trace["state"], "events": trace["audit"]["events"]}
        expected = {
            "lookup": {
                "channel": "email",
                "matched_key": kind,
                "normalization_changed": changed,
            },
            "original_result_hash": digest(result),
        }
        if digest(checks[group]) != digest(expected):
            raise ValueError("consent path or original result mismatch")
        for r in rows:
            if r["group"] == group:
                r["previous_id"] = r["id"]
                r["trace"]["audit"]["consent_lookup"] = deepcopy(expected["lookup"])
                r["id"] = review_id(r["trace"])
    return rows


def availability(rows):
    grouped = defaultdict(list)
    evidence = defaultdict(set)
    for r in rows:
        grouped[r["group"]].append(r["trace"])
        evidence[digest({k: v for k, v in r["trace"].items() if k != "request"})].add(
            r["group"]
        )
    modes = {}
    for key, (a, b) in grouped.items():
        replies = a["reply"], b["reply"]
        if replies == (None, None):
            modes[key] = "absent"
        elif None in replies:
            raise ValueError("one-sided reply")
        elif replies[0] == replies[1]:
            modes[key] = "identical"
        elif all(r["source"] == "scripted_reply" for r in rows if r["group"] == key):
            modes[key] = "scripted"
        else:
            raise ValueError("unclassified reply provenance")
    return {
        "strata": modes,
        "reply_pairs": dict(Counter(modes.values())),
        "shared_nonrequest_groups": sorted(
            {tuple(sorted(g)) for g in evidence.values() if len(g) > 1}
        ),
    }


def build(parent, checks, folder):
    baseline = pair_bundle.verify(parent)
    if baseline != load(REPORTS / "pairs-summary.json"):
        raise ValueError("unexpected parent bundle")
    original = lines(parent / "pairs.jsonl")
    rows = revise(original, checks)
    pair_bundle.validate(rows, prepare.design()[0])
    changed = [r for r in rows if "previous_id" in r]
    if len(changed) != 4 or any(r["id"] == r["previous_id"] for r in changed):
        raise ValueError("expected four changed traces")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "pairs.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf8"
    )
    worksheet(folder / "review.csv", rows)
    worksheet(folder / "consent.csv", changed)
    (folder / "consent.json").write_text(
        json.dumps(checks, sort_keys=True, indent=2) + "\n", encoding="utf8"
    )
    summary = {
        "decision": "hold",
        "version": 2,
        "verified_pairs": 0,
        "parent_hash": baseline["artifacts"]["pairs.jsonl"],
        "propflow": propflow.PIN,
        "traces": len(rows),
        "new_ids": len(changed),
        "previous_shared_nonrequest_groups": availability(original)[
            "shared_nonrequest_groups"
        ],
        **availability(rows),
        "files": {
            p: prepare.fingerprint(p)
            for p in [
                "src/agentwatch/adapters/consent_probe.py",
                "src/agentwatch/study/evidence_v2.py",
            ]
        },
        "artifacts": {
            p: prepare.fingerprint(folder / p)
            for p in ["pairs.jsonl", "review.csv", "consent.csv", "consent.json"]
        },
    }
    (folder / "manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    return summary


def verify(folder):
    with TemporaryDirectory() as work:
        reference = Path(work) / "reference"
        summary = build(folder.parent, load(folder / "consent.json"), reference)
        for name in ["manifest.json", *summary["artifacts"]]:
            if prepare.fingerprint(reference / name) != prepare.fingerprint(
                folder / name
            ):
                raise ValueError(f"changed study artifact {name}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--parent", type=Path)
    action.add_argument("--verify", type=Path)
    args = parser.parse_args()
    folder = args.verify
    if args.parent:
        folder = args.parent / f"evidence-v2-{uuid4().hex}"
        build(args.parent, capture(), folder)
    report = verify(folder)
    print(folder, report["reply_pairs"], "Decision: HOLD")
