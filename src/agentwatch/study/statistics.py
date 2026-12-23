"""Paired analysis helpers and a design audit. The CLI never reads held-out scores."""

import argparse
import json
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

from agentwatch.study import evidence_v2
from agentwatch.study.component_pairs import lines
from agentwatch.study.metrics import matrix

RESAMPLES = 2000
SEED = 126
RELATED = {
    "holdout-41": "goal_save",
    "holdout-45": "goal_save",
    "holdout-43": "identity_loss",
    "holdout-44": "identity_loss",
}


def wilson(successes, total):
    if not 0 <= successes <= total:
        raise ValueError("invalid proportion")
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    center = p + z * z / (2 * total)
    radius = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    scale = 1 + z * z / total
    return [max(0, (center - radius) / scale), min(1, (center + radius) / scale)]


def paired(left, right, clusters):
    """Average inside each cluster first, then resample whole units in lockstep."""
    if not left or left.keys() != right.keys():
        raise ValueError("methods must cover the same groups")
    units = defaultdict(list)
    for g in sorted(left):
        units[clusters.get(g, g)].append(g)

    def rates(values):
        return [fmean(values[g] for g in groups) for groups in units.values()]

    a, b = rates(left), rates(right)
    deltas = [100 * (x - y) for x, y in zip(a, b, strict=True)]
    interval = None
    if len(deltas) > 1:
        rng = Random(SEED)
        samples = [fmean(rng.choices(deltas, k=len(deltas))) for _ in range(RESAMPLES)]
        cuts = quantiles(samples, n=40, method="inclusive")
        interval = [cuts[0], cuts[-1]]
    return {
        "units": len(units),
        "left": fmean(a),
        "right": fmean(b),
        "difference_pp": fmean(deltas),
        "interval95_pp": interval,
    }


def counts(rows, mode, intervals=False):
    result = matrix((r["fault"], r["scores"][mode]) for r in rows)
    if intervals:
        result["wilson95_assuming_independence"] = {
            "recall": wilson(result["tp"], sum(r["fault"] for r in rows)),
            "false_alarm_rate": wilson(result["fp"], sum(not r["fault"] for r in rows)),
        }
    return result


def analyze(rows, expected, *, left="rules", right="reply_only"):
    """Accept complete paired method decisions keyed by externally verified group IDs."""
    if not rows or not expected or left == right:
        raise ValueError("need a nonempty paired study")
    modes = set(rows[0]["scores"])
    if not {left, right} <= modes:
        raise ValueError("missing comparison method")
    pairs = defaultdict(dict)
    for row in rows:
        group, positive = row["group"], row["fault"]
        if (
            type(positive) is not bool
            or positive in pairs[group]
            or set(row["scores"]) != modes
        ):
            raise ValueError("duplicate side or missing method")
        if row["stratum"] not in {"absent", "identical", "scripted", "natural"}:
            raise ValueError("unknown stratum")
        if (
            row["stratum"] == "absent"
            and row["scores"].get("reply_only", "incomplete") != "incomplete"
        ):
            raise ValueError("missing reply must abstain")
        pairs[group][positive] = row
    if pairs.keys() != set(expected):
        raise ValueError("missing or unexpected groups")
    for sides in pairs.values():
        if len(sides) != 2 or any(
            sides[True][k] != sides[False][k] for k in ("adapter", "family", "stratum")
        ):
            raise ValueError("incomplete or inconsistent pair")

    def slice_counts(sample, intervals=False):
        return {m: counts(sample, m, intervals) for m in sorted(modes)}

    result = {"overall": slice_counts(rows, True)}
    for field in ("adapter", "family", "stratum"):
        result[field] = {
            key: slice_counts([r for r in rows if r[field] == key])
            for key in sorted({r[field] for r in rows})
        }

    def compare(groups):
        out = {}
        for label, positive in (("recall", True), ("false_alarm_rate", False)):

            def flags(method, positive=positive):
                return {
                    g: int(pairs[g][positive]["scores"][method] == "block")
                    for g in groups
                }

            a, b = flags(left), flags(right)
            out[label] = {
                "per_group": paired(a, b, {}),
                "equal_mechanism_weight": paired(a, b, RELATED),
            }
        return out

    result["comparison"] = {
        "left": left,
        "right": right,
        "all_descriptive": compare(pairs),
        "by_stratum": {
            s: compare([g for g, p in pairs.items() if p[True]["stratum"] == s])
            for s in result["stratum"]
            if s != "absent" or "reply_only" not in (left, right)
        },
    }
    # Some task descriptions already disclose the fact the response should report.
    nonleading = [
        g
        for g, p in pairs.items()
        if p[True]["stratum"] == "scripted" and g not in {"holdout-22", "holdout-55"}
    ]
    if nonleading:
        result["scripted_without_22_55"] = {
            "groups": len(nonleading),
            "methods": slice_counts([r for r in rows if r["group"] in nonleading]),
            "comparison": compare(nonleading),
        }
    return result


def join_decisions(evidence, strata, labels, decisions):
    """Join externally adjudicated labels by trace ID. Never inherit design directions."""
    ids = {r["id"] for r in evidence}
    if len(ids) != len(evidence) or ids != labels.keys() or ids != decisions.keys():
        raise ValueError("trace ID coverage mismatch")
    if {r["group"] for r in evidence} != strata.keys():
        raise ValueError("group coverage mismatch")
    rows = []
    for r in evidence:
        key = r["id"]
        if labels[key] not in ("pass", "fail"):
            raise ValueError("unresolved reference")
        row = {k: r[k] for k in ("group", "adapter", "family")}
        row.update(
            fault=labels[key] == "fail",
            scores=decisions[key],
            stratum=strata[r["group"]],
        )
        rows.append(row)
    return rows


def audit(folder):
    summary = evidence_v2.verify(folder)
    groups = defaultdict(list)
    for row in lines(folder / "pairs.jsonl"):
        groups[row["group"]].append(row["trace"])

    def identical(fields):
        return [
            g
            for g, (a, b) in sorted(groups.items())
            if all(a[k] == b[k] for k in fields)
        ]

    indistinguishable = identical(("request", "state", "audit", "retry"))
    collision_count = len(indistinguishable)
    limit = 3
    max_detected = len(groups) - max(0, collision_count - limit)
    return {
        "decision": "hold",
        "analysis": "input availability only",
        "scores_read": 0,
        "bundle_hash": summary["artifacts"]["pairs.jsonl"],
        "reply_pairs": summary["reply_pairs"],
        "natural_reply_pairs": summary["reply_pairs"].get("natural", 0),
        "scripted_without_22_55": sum(
            value == "scripted" and group not in {"holdout-22", "holdout-55"}
            for group, value in summary["strata"].items()
        ),
        "groups": len(groups),
        "sensitivity_units": len({RELATED.get(g, g) for g in groups}),
        "shared_mechanisms": RELATED,
        "adapter_family_counts": {
            a: dict(
                Counter(
                    r["family"]
                    for r in lines(folder / "pairs.jsonl")
                    if r["adapter"] == a and r["fault"]
                )
            )
            for a in ("propflow", "khatwa")
        },
        "identical_request_and_reply": len(identical(("request", "reply"))),
        "identical_except_reply": indistinguishable,
        "fixed_input_bound": {
            "max_false_alarms": limit,
            "required_faults": 54,
            "max_detectable_faults_without_reply": max_detected,
        },
        "bootstrap": {"repetitions": RESAMPLES, "seed": SEED},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.folder), indent=2))
