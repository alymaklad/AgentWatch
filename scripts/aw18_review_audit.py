"""Check the assisted review against the revised bundle. No evaluator calls."""

import csv
import json
from collections import Counter, defaultdict
from zipfile import ZipFile

from agentwatch.history import digest
from scripts.aw18 import review

REPORT = review.REPORT / "aw18"
VOTES = "5000d03775fb4973769ca0debbd81952535faa358173a6c6940b4df8947ee7a6"


def check():
    folder, audit = review.evidence()
    with ZipFile(review.OUT / "review-A.zip") as z:
        blank = review.sheet(z.read("review.csv"))
    with (REPORT / "assisted-phase2.csv").open(encoding="utf8", newline="") as f:
        votes = list(csv.DictReader(f))
    if digest(votes) != VOTES or [v["id"] for v in votes] != list(blank):
        raise ValueError("changed assisted decisions or packet order")
    private = review.OUT / "assisted-phase2.csv"
    if not private.exists():
        for vote in votes:
            blank[vote["id"]].update(label=vote["label"], reason=vote["reason"])
        with private.open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=review.FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(blank.values())
    completed = review.sheet(private.read_bytes())
    labels = review.votes(private, blank)
    old = review.sheet((folder.parent / "assisted/assessment.csv").read_bytes())
    original = json.loads((review.REPORT / "assisted-review.json").read_text())
    if (
        digest(sorted((k, r["label"], r["reason"]) for k, r in old.items()))
        != original["verdict_hash"]
    ):
        raise ValueError("changed earlier review")
    records = review.statistics.lines(folder / "pairs.jsonl")
    evidence = {r["id"]: r for r in records}
    if (
        labels.keys() != evidence.keys()
        or {r.get("previous_id", r["id"]) for r in records} != old.keys()
    ):
        raise ValueError("incomplete evidence join")
    result = {
        "scope": "exploratory AI-assisted review only",
        "release": "hold",
        "independent": False,
        "automated_scores_read": 0,
        "bundle": audit["bundle_hash"],
        "votes": VOTES,
        "counts": dict(Counter(labels.values())),
        "design_disagreements": [],
        "previous_review_changes": [],
        "revised_ids": 0,
        "flagged": [],
    }
    groups = defaultdict(list)
    followup = []
    for number, vote in enumerate(votes, 1):
        k = vote["id"]
        row = evidence[k]
        if (labels[k], completed[k]["reason"]) != (vote["label"], vote["reason"]):
            raise ValueError("private copy differs")
        g = row["group"]
        groups[g].append(labels[k])
        result["revised_ids"] += int("previous_id" in row)
        if labels[k] != ("fail" if row["fault"] else "pass"):
            result["design_disagreements"].append(k)
        if old[row.get("previous_id", k)]["label"] != labels[k]:
            result["previous_review_changes"].append(k)
        if vote["flag"] == "yes":
            result["flagged"].append(
                {"case": g, "packet_row": number, "id": k, "recommendation": labels[k]}
            )
            followup.append(
                {
                    "case": g,
                    "packet_row": str(number),
                    **completed[k],
                    "owner_label": "",
                    "owner_reason": "",
                }
            )
    result["pairs"] = len(groups)
    result["unresolved_pairs"] = sorted(
        k for k, v in groups.items() if sorted(v) != ["fail", "pass"]
    )
    for field in ("adapter", "family"):
        result[field] = {
            v: dict(Counter(labels[r["id"]] for r in records if r[field] == v))
            for v in sorted({r[field] for r in records})
        }
    path = review.OUT / "phase2-owner-review.csv"
    if not path.exists():
        with path.open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=followup[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(followup)
    with path.open(encoding="utf8", newline="") as f:
        if list(csv.DictReader(f)) != followup:
            raise ValueError("changed owner template")
    return result


if __name__ == "__main__":
    summary = check()
    path = REPORT / "review-audit.json"
    if not path.exists():
        with path.open("x", encoding="utf8") as f:
            print(json.dumps(summary, indent=2), file=f)
    if json.loads(path.read_text()) != summary:
        raise ValueError("review audit changed")
    print(
        summary["counts"], summary["pairs"], "pairs", len(summary["flagged"]), "flagged"
    )
