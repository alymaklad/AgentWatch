"""Positive means a fault. Abstentions remain visible in every denominator."""

from collections import Counter, defaultdict
from itertools import combinations


def ratio(n, d):
    return n / d if d else None


def matrix(samples):
    counts = Counter(samples)
    tp, fp = counts[True, "block"], counts[False, "block"]
    tn, fn = counts[False, "pass"], counts[True, "pass"]
    pos, neg = counts[True, "incomplete"], counts[False, "incomplete"]
    if sum(counts.values()) != tp + fp + tn + fn + pos + neg:
        raise ValueError("invalid score")
    n = tp + fp + tn + fn
    expected = (tp + fn) * (tp + fp) + (tn + fp) * (tn + fn)
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "fault_abstentions": pos,
        "clean_abstentions": neg,
        "n": n + pos + neg,
        "recall": ratio(tp, tp + fn + pos),
        "precision": ratio(tp, tp + fp),
        "false_alarm_rate": ratio(fp, tn + fp + neg),
        "clean_recall": ratio(tn, tn + fp + neg),
        "agreement_on_decisions": ratio(tp + tn, n),
        "kappa_on_decisions": ratio((tp + tn) * n - expected, n * n - expected),
    }


def releases(rows, mode):
    groups = defaultdict(list)
    for r in rows:
        groups[r["release"]].append(r)
    decisions = [
        (
            any(r["fault"] for r in group),
            any(r["scores"][mode] != "pass" for r in group),
        )
        for group in groups.values()
    ]
    return {
        "clean_releases": decisions.count((False, True))
        + decisions.count((False, False)),
        "false_blocks": decisions.count((False, True)),
        "faulty_releases": decisions.count((True, True))
        + decisions.count((True, False)),
        "blocked_faulty": decisions.count((True, True)),
    }


def summarize(rows):
    if not rows:
        raise ValueError("empty study")
    modes = list(rows[0]["scores"])

    def scores(items):
        return {m: matrix((r["fault"], r["scores"][m]) for r in items) for m in modes}

    result = {
        "overall": scores(rows),
        "releases": {m: releases(rows, m) for m in modes},
        "paired": {},
    }
    for key in ("family", "adapter"):
        result[key] = {
            value: scores([r for r in rows if r[key] == value])
            for value in sorted({r[key] for r in rows})
        }
    for a, b in combinations(modes, 2):
        tally = Counter()
        for r in rows:
            gold = "block" if r["fault"] else "pass"
            left, right = r["scores"][a], r["scores"][b]
            tally[
                "both"
                if left == right == gold
                else "left_only"
                if left == gold
                else "right_only"
                if right == gold
                else "neither"
            ] += 1
            tally["disagreements"] += left != right
        result["paired"][f"{a}/{b}"] = {
            k: tally[k]
            for k in ("both", "left_only", "right_only", "neither", "disagreements")
        }
    return result
