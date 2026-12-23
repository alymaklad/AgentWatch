"""Carry forward the owner's unaffected decisions and audit the six replacements."""

import csv
import json
from collections import Counter, defaultdict

from agentwatch.history import digest
from scripts import aw18_owner
from scripts.aw18_owner import REPORT, read
from scripts.aw18_revision.bundle import GROUPS, verify


def combine(rows, prior, votes):
    old = {r["id"]: r for r in prior}
    new = {r["id"]: r for r in votes}
    if len(new) != 6 or len(votes) != 6 or len(prior) != 120:
        raise ValueError("wrong review size")
    decisions = []
    for row in rows:
        key = row["id"]
        group = row["group"]
        revised = group in GROUPS
        previous = old.pop(row["previous_id"] if revised else key)
        if previous["case"] != group:
            raise ValueError("changed group")
        if revised:
            vote = new.pop(key)
            if (
                vote["label"] not in {"pass", "fail", "insufficient"}
                or not vote["reason"].strip()
            ):
                raise ValueError("missing judgment")
            decisions.append(
                {
                    "case": group,
                    "id": key,
                    "assisted": vote["label"],
                    "decision": vote["label"],
                    "source": "assisted revision",
                    "reason": vote["reason"],
                }
            )
        else:
            decisions.append(previous)
    if old or new:
        raise ValueError("unmatched review")
    return decisions


def main():
    aw18_owner.main()
    rows, manifest = verify()
    votes = read(REPORT / "revision-review.csv")
    prior = read(REPORT / "phase2-decisions.csv")
    decisions = combine(rows, prior, votes)
    groups = defaultdict(list)
    for decision in decisions:
        groups[decision["case"]].append(decision["decision"])
    exceptions = {g: v for g, v in groups.items() if sorted(v) != ["fail", "pass"]}
    summary = {
        "evidence": manifest,
        "prior": digest(prior),
        "votes": digest(votes),
        "decisions": digest(decisions),
        "counts": dict(Counter(r["decision"] for r in decisions)),
        "rechecked": len(votes),
        "retained": len(decisions) - len(votes),
        "opposite_label_pairs": len(groups) - len(exceptions),
        "exceptions": exceptions,
        "automated_scores_read": 0,
        "status": "exploratory review only",
    }
    path = REPORT / "revision-decisions.csv"
    if not path.exists():
        with path.open("x", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=decisions[0], lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(decisions)
    audit = REPORT / "revision-audit.json"
    if not audit.exists():
        audit.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    if read(path) != decisions or json.loads(audit.read_text()) != summary:
        raise ValueError("changed revision outputs")
    print("Revision", summary["counts"], exceptions)


if __name__ == "__main__":
    main()
