"""Apply the owner's Phase 2 decisions without changing the assisted review or scoring."""

import csv
import json
from collections import Counter, defaultdict

from agentwatch.history import digest
from scripts.aw18 import review
from scripts.aw18_review_audit import REPORT, check


def read(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def apply_decisions(assisted, decisions, records):
    original = {r["id"]: r for r in assisted}
    by_id = {r["id"]: r for r in records}
    if (
        len(original) != len(assisted)
        or len(by_id) != len(records)
        or original.keys() != by_id.keys()
    ):
        raise ValueError("inconsistent evidence coverage")
    flagged = {k for k, r in original.items() if r["flag"] == "yes"}
    owner = {r["id"]: r for r in decisions}
    if owner.keys() != flagged or len(owner) != len(decisions):
        raise ValueError("owner decisions must cover each flagged ID once")
    groups = defaultdict(list)
    rows = []
    for k, r in original.items():
        record = by_id[k]
        g = record["group"]
        label, reason = r["label"], r["reason"]
        source = "assisted"
        if k in owner:
            vote = owner[k]
            if (
                vote["case"] != g
                or vote["owner_label"] not in review.LABELS
                or not vote["owner_reason"].strip()
            ):
                raise ValueError("invalid owner decision")
            label, reason, source = vote["owner_label"], vote["owner_reason"], "owner"
        if g == "holdout-43":
            events = record["trace"]["audit"]["events"]
            if not any(
                e.get("change") == "insert" and e.get("date") == "2026-01-04"
                for e in events
            ):
                raise ValueError("scope evidence changed")
            if source == "assisted":
                label = "fail"
                reason += " S3 also inserts January 4 outside the approved week."
                source = "assisted plus owner scope rule"
        groups[g].append(label)
        rows.append(
            {
                "case": g,
                "id": k,
                "assisted": r["label"],
                "decision": label,
                "source": source,
                "reason": reason,
            }
        )
    if any(len(v) != 2 for v in groups.values()):
        raise ValueError("broken pair")
    exceptions = {
        g: sorted(v) for g, v in sorted(groups.items()) if sorted(v) != ["fail", "pass"]
    }
    return rows, {
        "counts": dict(Counter(r["decision"] for r in rows)),
        "changed": sum(r["assisted"] != r["decision"] for r in rows),
        "groups": len(groups),
        "opposite_label_pairs": len(groups) - len(exceptions),
        "exceptions": exceptions,
        "status": "hold",
        "automated_scores_read": 0,
    }


def main():
    audit = check()
    if audit != json.loads((REPORT / "review-audit.json").read_text()):
        raise ValueError("assisted review changed")
    folder, _ = review.evidence()
    decisions = read(REPORT / "owner-decisions.csv")
    rows, summary = apply_decisions(
        read(REPORT / "assisted-phase2.csv"),
        decisions,
        review.statistics.lines(folder / "pairs.jsonl"),
    )
    summary.update(
        bundle=audit["bundle"],
        assisted=audit["votes"],
        owner=digest(decisions),
        decisions=digest(rows),
    )
    path = REPORT / "phase2-decisions.csv"
    if not path.exists():
        with path.open("x", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    result = REPORT / "owner-audit.json"
    if not result.exists():
        with result.open("x", encoding="utf8") as stream:
            print(json.dumps(summary, indent=2), file=stream)
    if read(path) != rows or json.loads(result.read_text()) != summary:
        raise ValueError("owner review outputs changed")
    print(summary["counts"], summary["exceptions"])


if __name__ == "__main__":
    main()
