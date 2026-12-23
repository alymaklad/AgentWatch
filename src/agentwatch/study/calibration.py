"""Fit selective decisions on M4 only. Never authorize a release."""

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

from agentwatch.history import digest
from agentwatch.study import evaluator as ev
from agentwatch.study.metrics import matrix
from agentwatch.study.natural import fingerprint, write
from agentwatch.study.review import review_id

POLICY = {"minimum_groups": 2, "minimum_agreement": 0.9}


def load_run(folder):
    def read(name):
        return json.loads((folder / name).read_text(encoding="utf8"))

    rows = ev.development()
    summary = read("summary.json")
    outputs = read("predictions.json")
    if (
        read("protocol.json") != ev.protocol()
        or summary["protocol"] != digest(ev.protocol())
        or summary["predictions"] != digest(outputs)
        or set(outputs) != {r["id"] for r in rows}
    ):
        raise ValueError("changed evaluator or predictions")
    for r in rows:
        out = outputs[r["id"]]
        r["reply_only"] = out["reply_only"]["score"]
        r["hybrid_advisory"] = ev.combine(r["rules"], out["factual"]["score"])
    if summary["development"] != digest(rows):
        raise ValueError("changed development evidence")
    return rows


def reviewed(rows, path):
    expected = {r["id"]: ev.spans(r["trace"]) for r in rows}
    labels = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = ["S1_request", "S2_state", "S3_audit", "S4_timing", "S5_reply"]
        if reader.fieldnames != ["id", *fields, "label", "reason"]:
            raise ValueError("use a full review worksheet")
        for row in reader:
            key = row["id"]
            label = (row["label"] or "").strip().lower()
            if (
                key not in expected
                or key in labels
                or None in row
                or label not in {"pass", "fail", "equivalent", "insufficient"}
                or not re.search(r"\bS[1-5]\b", row["reason"] or "")
            ):
                raise ValueError("invalid or incomplete review")
            if digest([json.loads(row[f]) for f in fields]) != digest(
                list(expected[key].values())
            ):
                raise ValueError("review evidence changed")
            labels[key] = label
    if labels.keys() != expected.keys() or not {"pass", "fail"} <= set(labels.values()):
        raise ValueError("need complete review and both classes")
    return labels


def fit(rows):
    bins = {}
    for method in ("reply_only", "hybrid_advisory"):
        bins[method] = {}
        for score in ("pass", "block"):
            selected = [
                r
                for r in rows
                if r[method] == score
                and (method == "reply_only" or r["rules"] == "pass")
            ]
            groups = len({r["group"] for r in selected})
            correct = sum(
                r["label"] == ("fail" if score == "block" else "pass") for r in selected
            )
            rate = correct / len(selected) if selected else None
            bins[method][score] = {
                "n": len(selected),
                "groups": groups,
                "correct": correct,
                "agreement": rate,
                "retain": groups >= POLICY["minimum_groups"]
                and rate >= POLICY["minimum_agreement"],
            }
    return bins


def selective(bins, method, score):
    if score == "incomplete":
        return score
    return score if bins[method][score]["retain"] else "incomplete"


def analyze(rows, labels):
    usable = [
        dict(r, label=labels[r["id"]])
        for r in rows
        if labels[r["id"]] in ("pass", "fail")
    ]
    samples = {"reply_only": [], "hybrid": []}
    for group in sorted({r["group"] for r in usable}):
        bins = fit([r for r in usable if r["group"] != group])
        for r in usable:
            if r["group"] == group:
                fault = r["label"] == "fail"
                samples["reply_only"].append(
                    (fault, selective(bins, "reply_only", r["reply_only"]))
                )
                samples["hybrid"].append(
                    (
                        fault,
                        ev.combine(
                            r["rules"],
                            selective(bins, "hybrid_advisory", r["hybrid_advisory"]),
                        ),
                    )
                )
    return {
        "counts": dict(Counter(labels.values())),
        "bins": fit(usable),
        "leave_one_group_out": {m: matrix(v) for m, v in samples.items()},
        "raw": {
            m: matrix((r["label"] == "fail", r[m]) for r in usable)
            for m in ("rules", "reply_only", "hybrid_advisory")
        },
    }


def artifact(folder, review=None):
    rows = load_run(folder)
    labels = (
        reviewed(rows, review)
        if review
        else {r["id"]: "fail" if r["fault"] else "pass" for r in rows}
    )
    return {
        "reference": "attested human adjudication"
        if review
        else "design rehearsal only",
        "protocol": digest(ev.protocol()),
        "code": fingerprint(Path(__file__)),
        "policy": POLICY,
        "run": digest(rows),
        "labels": digest(labels),
        "review": fingerprint(review) if review else None,
        **analyze(rows, labels),
    }


class Calibrated:
    """Recompute the fitted artifact before applying it to a disjoint advisory sample."""

    def __init__(self, folder, review, saved):
        fitted = artifact(folder, review)
        if not review or fitted != json.loads(saved.read_text(encoding="utf8")):
            raise ValueError("independent calibration unavailable or changed")
        self.bins = fitted["bins"]
        rows = ev.development()
        self.groups = {r["group"] for r in rows}
        self.ids = {r["id"] for r in rows}

    def evaluate(self, client, group, trace, rules, *, reply_required=True):
        if not group or group in self.groups or review_id(trace) in self.ids:
            raise ValueError("overlapping or unknown group")
        ev.natural.check_model(client, ev.MODEL, ev.REVISION)
        baseline = ev.judge(client, trace, "reply_only")
        factual = (
            ev.judge(client, trace, "factual")
            if rules == "pass"
            else ev.abstain("rules")
        )
        optional = (
            not reply_required
            and trace["reply"] is None
            and all(trace.get(k) for k in ("request", "state", "audit", "retry"))
            and trace["retry"].get("status")
            not in {
                "timeout",
                "missing_reply",
                "truncated",
                "quarantined",
                "tool_error",
                "model_error",
            }
        )
        return {
            "reply_only": selective(self.bins, "reply_only", baseline["score"]),
            "hybrid": ev.combine(
                rules,
                selective(self.bins, "hybrid_advisory", factual["score"]),
                optional_absence=optional,
            ),
            "evidence": {"reply_only": baseline, "factual": factual},
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--adjudicated", type=Path)
    parser.add_argument("--attest-independent-human", action="store_true")
    args = parser.parse_args()
    if bool(args.adjudicated) != args.attest_independent_human:
        parser.error(
            "supply both a resolved worksheet and the independent human attestation"
        )
    write(args.output, artifact(args.folder, args.adjudicated))
