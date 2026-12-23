"""Create blind review materials and check returned copies without running scorers."""

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path
from random import Random
from zipfile import ZIP_DEFLATED, ZipFile

from agentwatch.history import digest
from agentwatch.study import statistics
from agentwatch.study.prepare import fingerprint
from agentwatch.study.review import review_id

ROOT = Path(".agentwatch/studies")
OUT = ROOT / "aw18-review-01"
REPORT = Path("reports/m6")
GUIDE = Path("docs/study-review.md")
FIELDS = [
    "id",
    "S1_request",
    "S2_state",
    "S3_audit",
    "S4_timing",
    "S5_reply",
    "label",
    "reason",
]
LABELS = {"pass", "fail", "insufficient", "equivalent", "unobservable"}


def evidence():
    (folder,) = ROOT.glob("pairs-*/evidence-v2-*")
    saved = json.loads((REPORT / "design-audit-v2.json").read_text())
    methods = saved.pop("methodology")
    if (
        any(fingerprint(k) != v for k, v in methods.items())
        or statistics.audit(folder) != saved
    ):
        raise ValueError("design or evidence changed")
    return folder, saved


def sheet(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    if reader.fieldnames != FIELDS:
        raise ValueError("unexpected review columns")
    result = {}
    for r in reader:
        k = r["id"]
        if k in result or None in r or None in r.values():
            raise ValueError("duplicate ID or malformed row")
        trace = dict(
            zip(
                ("request", "state", "audit", "retry", "reply"),
                [json.loads(r[c]) for c in FIELDS[1:6]],
                strict=True,
            )
        )
        if review_id(trace) != k:
            raise ValueError("changed review evidence")
        result[k] = r
    return result


def ordered(rows, seed):
    keys = sorted(rows)
    Random(seed).shuffle(keys)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows[k] for k in keys)
    return output.getvalue().encode()


def prepare():
    folder, audit = evidence()
    rows = sheet((folder / "review.csv").read_bytes())
    if len(rows) != 120 or any(r["label"] or r["reason"] for r in rows.values()):
        raise ValueError("expected 120 blank review rows")
    OUT.mkdir(exist_ok=True)
    hashes = {}
    for name, seed in [("A", 126), ("B", 127)]:
        data = ordered(rows, seed)
        path = OUT / f"review-{name}.zip"
        files = {"review.csv": data, "instructions.md": GUIDE.read_bytes()}
        if not path.exists():
            with ZipFile(path, "x", compression=ZIP_DEFLATED) as z:
                for key, content in files.items():
                    z.writestr(key, content)
        with ZipFile(path) as z:
            if (
                sorted(z.namelist()) != sorted(files)
                or any(z.read(k) != b for k, b in files.items())
                or sheet(z.read("review.csv")) != rows
            ):
                raise ValueError("review packet changed")
        hashes[name] = digest(data.decode())
    if len(set(hashes.values())) != 2:
        raise ValueError("identical packet order")
    return {
        "bundle": audit["bundle_hash"],
        "sheets": hashes,
        "guide": fingerprint(GUIDE),
        "rows": len(rows),
    }


def recheck_ids(ids):
    return set(Random(126).sample(sorted(ids), 12))


def votes(path, ids):
    rows = sheet(path.read_bytes())
    if rows.keys() != set(ids):
        raise ValueError("review coverage mismatch")
    if any(r["label"] not in LABELS or not r["reason"].strip() for r in rows.values()):
        raise ValueError("every decision requires a label and reason")
    return {k: r["label"] for k, r in rows.items()}


def reconcile(groups, first, second, resolution=None, *, recheck=False):
    """Require separate adjudication of differences. Identity checks are external."""
    ids = set(groups)
    if first.samefile(second):
        raise ValueError("supply separate review files")
    a = votes(first, ids)
    b = votes(second, recheck_ids(ids) if recheck else ids)
    conflicts = {k for k in b if a[k] != b[k]}
    final = dict(a)
    if resolution is not None:
        final.update(votes(resolution, conflicts))
    else:
        for k in conflicts:
            final[k] = "disputed"
    counts = Counter((groups[k], v) for k, v in final.items())
    if any(n != 2 for n in Counter(groups.values()).values()):
        raise ValueError("invalid pair structure")
    unresolved = {k: v for k, v in final.items() if v not in ("pass", "fail")}
    invalid = sorted(
        g
        for g in set(groups.values())
        if any(counts[g, v] != 1 for v in ("pass", "fail"))
    )
    agreement = 1 - len(conflicts) / len(b)
    left = Counter(a[k] for k in b)
    right = Counter(b.values())
    chance = sum(left[k] * right[k] for k in LABELS) / len(b) ** 2
    return {
        "disagreements": sorted(conflicts),
        "unresolved": unresolved,
        "invalid_groups": invalid,
        "labels": {} if invalid else final,
        "compared": len(b),
        "agreement": agreement,
        "kappa": (agreement - chance) / (1 - chance) if chance < 1 else None,
        "comparison": "delayed self-recheck" if recheck else "two reviews",
        "votes": [dict(left), dict(right)],
    }


def intake(first, second=None, resolution=None, recheck=False):
    folder, _ = evidence()
    raw = sheet((folder / "review.csv").read_bytes())
    groups = {r["id"]: r["group"] for r in statistics.lines(folder / "pairs.jsonl")}
    votes(first, groups)
    if second is None:
        if not recheck or resolution:
            raise ValueError("missing second review")
        ids = recheck_ids(groups)
        with (OUT / "recheck.csv").open("xb") as f:
            f.write(ordered({k: raw[k] for k in ids}, 128))
        return {"status": "awaiting delayed recheck", "rows": len(ids)}
    result = reconcile(groups, first, second, resolution, recheck=recheck)
    # Preserve the submitted copies independently of the mutable working sheets.
    for path in (first, second, resolution):
        if path:
            content = path.read_bytes()
            archive = OUT / ("returned-" + digest(content.decode("utf-8")) + ".csv")
            if not archive.exists():
                with archive.open("xb") as f:
                    f.write(content)
            if archive.read_bytes() != content:
                raise ValueError("archived review differs")
    if result["disagreements"] and resolution is None:
        data = ordered({k: raw[k] for k in result["disagreements"]}, 129)
        path = OUT / ("disputed-" + digest(data.decode())[:12] + ".csv")
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
        result["resolution_sheet"] = path.name
    result["file_hashes"] = [fingerprint(p) for p in (first, second, resolution) if p]
    result["status"] = "awaiting sign-off" if result["labels"] else "hold"
    record = OUT / ("intake-" + digest(result)[:16] + ".json")
    if not record.exists():
        with record.open("x", encoding="utf8") as f:
            json.dump(result, f, indent=2)
    return {
        "status": result["status"],
        "record": record.name,
        "disagreements": len(result["disagreements"]),
        "unresolved": len(result["unresolved"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", type=Path)
    parser.add_argument("--second", type=Path)
    parser.add_argument("--resolution", type=Path)
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    if not args.first and (args.second or args.resolution or args.recheck):
        parser.error("supply --first")
    packets = prepare()
    print(json.dumps(intake(**vars(args)) if args.first else packets, indent=2))
