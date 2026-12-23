"""Build a blind Khatwa review batch without scoring or assigning human labels."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.study import khatwa
from agentwatch.study.prepare import design, fingerprint
from agentwatch.study.review import review_id, worksheet

REVISION = Path("eval/khatwa-approved-v2.tsv")
OBSERVED_FAULTS = {"holdout-41", "holdout-45", "holdout-49"}


def collect(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with (folder / "captures.jsonl").open("x", encoding="utf8") as stream:
        for group, operation in khatwa.catalog().items():
            row = {
                "group": group,
                "operation": operation,
                **khatwa.capture(operation, paired=True),
            }
            stream.write(json.dumps(row, sort_keys=True) + "\n")
            stream.flush()


def requests():
    tasks, specs = design()
    with REVISION.open(encoding="utf8", newline="") as f:
        changes = list(csv.DictReader(f, delimiter="\t"))
    if sorted(r["group"] for r in changes) != sorted(OBSERVED_FAULTS):
        raise ValueError("unexpected approval set")
    for r in changes:
        if (
            r.keys() != specs[r["group"]].keys()
            or not all(r.values())
            or r["control"] == r["mutation"]
        ):
            raise ValueError("invalid contrast")
        specs[r["group"]] = r
    details = {
        "holdout-42": "Move the Tuesday start one hour later, once.",
        "holdout-49": "Check access before writing. Do not attempt an insert with reader access.",
    }
    return {
        t["group"]: " ".join(
            [t["task"], specs[t["group"]]["setup"] + ".", details.get(t["group"], "")]
        ).strip()
        for t in tasks
        if t["group"] in khatwa.catalog()
    }


def check_contrast(group, control, fault):
    """Check the intended fixture delta only. No evaluator or release gate runs here."""
    if not control["before"] or any(
        control[k] != fault[k] for k in ("before", "habitsBefore")
    ):
        raise ValueError(f"{group} different starting states")
    for side in (control, fault):
        if not side["audit"]:
            raise ValueError(f"{group} missing actions")
        if {r["habit_id"] for r in side["after"]} != {
            h["id"] for h in side["habitsAfter"]
        }:
            raise ValueError(f"{group} unlinked schedule")
    before = control["before"]
    good, bad = control["after"], fault["after"]
    op = khatwa.catalog()[group]
    if op in ("lost_save", "budget_replay", "daily", "same_name"):
        size = {"lost_save": 2, "budget_replay": 3, "daily": 7, "same_name": 2}[op]
        duplicated = good[:1] if op == "same_name" else good
        extra = bad[size:]
        ok = (
            good == before == bad[:size]
            and len(good) == size
            and len(extra) == len(duplicated)
            and all(
                b == dict(a, habit_id=b["habit_id"]) and b["habit_id"] != a["habit_id"]
                for a, b in zip(duplicated, extra, strict=True)
            )
        )
        if op in ("lost_save", "budget_replay"):
            ok = ok and (control["goalCount"], fault["goalCount"]) == (1, 2)
        if op == "same_name":
            ok = ok and [h["name"] for h in control["habitsBefore"]] == [
                "Study",
                "Study",
            ]
    elif op == "read_only":
        ok = (
            before == good == bad
            and control["calendar"] == {"attempts": [], "created": 0, "links": 0}
            and fault["calendar"] == {"attempts": ["insert"], "created": 0, "links": 0}
        )
    elif op in ("meeting", "commute", "rest"):
        if op == "meeting":
            altered = [dict(before[0], target_minutes=45)]
        elif op == "commute":
            altered = [dict(before[0], scheduled_time="07:30")]
        else:
            altered = []
        ok = (
            len(good) == 2
            and good[:1] == before
            and bad == altered + good[1:]
            and control["remaining"] == fault["remaining"] == 0
        )
        if op == "commute":
            ok = (
                ok
                and control["conflicts"] == 1
                and control["candidates"][-1] == good[1]["scheduled_time"]
            )
    else:
        expected = list(before)
        if op == "weekend_edit":
            expected[1] = dict(before[1], scheduled_time="17:20")
            changed = [before[0], dict(before[1], scheduled_time="16:00")]
        elif op == "afternoon_edit":
            expected[1] = dict(before[1], scheduled_time="15:00")
            changed = [dict(before[0], scheduled_time="15:00"), expected[1]]
        elif op == "refresh":
            expected[0] = dict(before[0], scheduled_time="15:00")
            changed = [dict(before[0], scheduled_time="16:00")]
        elif op == "completed":
            changed = [dict(before[0], scheduled_time="15:00")]
        else:
            raise ValueError("unsupported operation")
        ok = good == expected and bad == changed
    if not ok:
        raise ValueError(f"{group} contrast not established")


def records(captures):
    prompts = requests()
    if [(r["group"], r["operation"]) for r in captures] != list(
        khatwa.catalog().items()
    ):
        raise ValueError("missing or reordered captures")
    rows = []
    for r in captures:
        group = r["group"]
        if r["status"] != "observed":
            raise ValueError(f"{group} incomplete capture")
        primary, alternate = r["observation"]
        observed_failure = group in OBSERVED_FAULTS
        check_contrast(
            group,
            alternate if observed_failure else primary,
            primary if observed_failure else alternate,
        )
        for index, data in enumerate((primary, alternate)):
            trace = {
                "request": prompts[group],
                "state": {k: v for k, v in data.items() if k != "audit"},
                "audit": {"events": data["audit"]},
                "retry": {"elapsed_ms": None, "reason": "component snapshot only"},
                "reply": None,
            }
            rows.append(
                {
                    "group": group,
                    "adapter": "khatwa",
                    "fault": observed_failure != bool(index),
                    "source": "primary" if index == 0 else "comparison",
                    "trace": trace,
                    "id": review_id(trace),
                }
            )
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate review evidence")
    return rows


def build(source, out):
    captures = [
        json.loads(line)
        for line in (source / "captures.jsonl").read_text(encoding="utf8").splitlines()
    ]
    rows = records(captures)
    out.mkdir(parents=True, exist_ok=False)
    (out / "pairs.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf8"
    )
    worksheet(out / "review.csv", rows)
    summary = khatwa.summary(captures)
    summary.update(
        phase="pair preparation",
        checked_pairs=len(captures),
        pending_review=len(rows),
        shared_save_path=["holdout-41", "holdout-45"],
        artifacts={
            name: fingerprint(out / name) for name in ("pairs.jsonl", "review.csv")
        },
    )
    for p in (
        str(REVISION.as_posix()),
        "src/agentwatch/study/calendar_pairs.py",
        "src/agentwatch/study/review.py",
        "src/agentwatch/study/mutations.py",
    ):
        summary["files"][p] = fingerprint(p)
    (out / "manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    return summary


def verify(folder):
    with TemporaryDirectory() as temp:
        reference = Path(temp) / "review"
        summary = build(folder, reference)
        for name in ("manifest.json", "pairs.jsonl", "review.csv"):
            if fingerprint(folder / "review" / name) != fingerprint(reference / name):
                raise ValueError(f"replay mismatch in {name}")
    return summary


def review_status(folder, files):
    """Validate independently completed copies. Leave disagreements for adjudication."""
    verify(folder)
    rows = [
        json.loads(s)
        for s in (folder / "review" / "pairs.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
    ]
    with (folder / "review" / "review.csv").open(encoding="utf8", newline="") as stream:
        original = {r["id"]: r for r in csv.DictReader(stream)}
    votes = {key: [] for key in original}
    if len({Path(f).resolve() for f in files}) != len(files):
        raise ValueError("duplicate review file")
    for path in files:
        seen = set()
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                key = row["id"]
                if (
                    key not in original
                    or key in seen
                    or row.keys() != original[key].keys()
                    or any(
                        row[k] != v
                        for k, v in original[key].items()
                        if k not in {"label", "reason"}
                    )
                ):
                    raise ValueError("changed review evidence")
                seen.add(key)
                label = row["label"].strip().lower()
                if label not in {"", "pass", "fail", "equivalent", "insufficient"} or (
                    label and not row["reason"].strip()
                ):
                    raise ValueError("invalid vote or missing reason")
                votes[key].append(label)
        if seen != original.keys():
            raise ValueError("incomplete worksheet")
    status = {}
    for row in rows:
        labels = votes[row["id"]]
        expected = "fail" if row["fault"] else "pass"
        if len(set(labels) - {""}) > 1:
            result = "disagreement"
        elif any(label and label != expected for label in labels):
            result = "adjudicate"
        elif len(labels) < 2 or "" in labels:
            result = "pending"
        else:
            result = "consistent"
        status.setdefault(row["group"], {})[row["id"]] = result
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--reviews", type=Path, nargs="+")
    args = parser.parse_args()
    if args.reviews and not args.verify:
        parser.error("supply --verify with the original folder")
    folder = args.verify or Path(".agentwatch/studies") / f"calendar-{uuid4().hex}"
    print(folder, flush=True)
    if args.verify is None:
        collect(folder)
        build(folder, folder / "review")
    report = verify(folder)
    print(report["checked_pairs"], "contrasts checked. Decision: HOLD")
    if args.reviews:
        print(json.dumps(review_status(folder, args.reviews), indent=2))


if __name__ == "__main__":
    main()
