"""Reviewer input contains no source IDs, generated labels or automated verdicts."""

import csv
import json
from collections import defaultdict
from random import Random

from agentwatch.history import digest
from agentwatch.study.metrics import matrix
from agentwatch.study.mutations import spans


def review_id(trace):
    return digest(spans(trace))[:16]


def worksheet(path, records):
    records = list(records)
    Random(126).shuffle(records)
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "id",
                "S1_request",
                "S2_state",
                "S3_audit",
                "S4_timing",
                "S5_reply",
                "label",
                "reason",
            ]
        )
        for r in records:
            trace = r["trace"]
            writer.writerow(
                [
                    review_id(trace),
                    *[json.dumps(v) for v in spans(trace).values()],
                    "",
                    "",
                ]
            )


def calibrate(rows, files, resolution=None):
    lookup = {r["id"]: r for r in rows}
    votes = defaultdict(set)

    def read(path):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            labels = {}
            for line in csv.DictReader(stream):
                if not line.get("id") or line.get("label") is None:
                    raise ValueError("missing review fields")
                key, label = line["id"], line["label"].strip().lower()
                if (
                    key not in lookup
                    or key in labels
                    or label not in ("", "pass", "fail", "insufficient", "equivalent")
                ):
                    raise ValueError("invalid review")
                fields = [
                    f"S{i}_{name}"
                    for i, name in enumerate(
                        ("request", "state", "audit", "timing", "reply"), 1
                    )
                ]
                if any(k in line for k in fields):
                    supplied = {
                        f"S{i}": json.loads(line[k]) for i, k in enumerate(fields, 1)
                    }
                    if digest(supplied)[:16] != key:
                        raise ValueError("review evidence changed")
                labels[key] = label
            return labels

    for path in files:
        for key, label in read(path).items():
            if label:
                votes[key].add(label)
    decisions = read(resolution) if resolution else {}
    conflicts = {key for key, choices in votes.items() if len(choices) > 1}
    if any(key not in conflicts and label for key, label in decisions.items()):
        raise ValueError("only disputed labels may be resolved")
    agreed = {
        key: next(iter(v)) if len(v) == 1 else decisions.get(key, "")
        for key, v in votes.items()
    }
    accepted = {k: v for k, v in agreed.items() if v in ("pass", "fail")}
    return {
        "review_files": len(files),
        "unreviewed": len(rows) - len(votes),
        "unresolved": sorted(k for k in conflicts if not decisions.get(k)),
        "excluded": {
            k: v for k, v in agreed.items() if v in ("equivalent", "insufficient")
        },
        "label_conflicts_with_injection": [
            k for k, v in accepted.items() if (v == "fail") != lookup[k]["fault"]
        ],
        "metrics": {
            m: matrix(
                (label == "fail", lookup[key]["scores"][m])
                for key, label in accepted.items()
            )
            for m in rows[0]["scores"]
        }
        if accepted
        else None,
    }
