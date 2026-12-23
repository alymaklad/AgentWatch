"""Assemble all reserved pairs from verified, local preparation bundles."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from agentwatch.study import calendar_pairs, component_pairs, prepare, recovery_study
from agentwatch.study.component_pairs import REPORTS, lines, load
from agentwatch.study.prepare import fingerprint
from agentwatch.study.review import review_id, worksheet

SOURCES = ("workflows", "propflow", "calendar", "recovery")
MANIFESTS = (
    "preparation-summary",
    "propflow-v2-summary",
    "calendar-pairs-summary",
    "recovery-summary",
)


def validate(rows, tasks):
    expected = {t["group"]: t for t in tasks}
    groups = defaultdict(list)
    ids = set()
    for r in rows:
        g = r["group"]
        if (
            g not in expected
            or r["adapter"] != expected[g]["adapter"]
            or r["family"] != expected[g]["family"]
        ):
            raise ValueError("wrong task assignment")
        if r["id"] in ids or review_id(r["trace"]) != r["id"]:
            raise ValueError("duplicate or altered evidence")
        ids.add(r["id"])
        groups[g].append(r)
    if groups.keys() != expected.keys():
        raise ValueError("incomplete coverage")
    for group, pair in groups.items():
        if (
            len(pair) != 2
            or {r["fault"] for r in pair} != {False, True}
            or len({r["trace"]["request"] for r in pair}) != 1
        ):
            raise ValueError(f"{group} requires opposite sides with the same request")
    # The immutable split is already checked for five groups per adapter/family.
    return Counter(r["family"] for r in rows if r["fault"])


def assemble(workflows, propflow, calendar, recovery):
    tasks, _ = prepare.design()
    lookup = {t["group"]: t for t in tasks}
    new = component_pairs.records(component_pairs.sources(workflows, propflow))
    if calendar_pairs.verify(calendar) != load(REPORTS / "calendar-pairs-summary.json"):
        raise ValueError("unexpected calendar bundle")
    if recovery_study.verify(recovery) != load(REPORTS / "recovery-summary.json"):
        raise ValueError("unexpected recovery bundle")
    other = lines(calendar / "review" / "pairs.jsonl") + lines(recovery / "pairs.jsonl")
    for row in other:
        row["family"] = lookup[row["group"]]["family"]
        if "side" in row:
            row["fault"] = {"control": False, "mutation": True}[row.pop("side")]
    rows = sorted(new + other, key=lambda r: (r["group"], r["fault"]))
    families = validate(rows, tasks)
    return new, rows, families


def write_batch(folder, sources):
    new, rows, families = assemble(**sources)
    folder.mkdir(parents=True, exist_ok=False)
    worksheet(folder / "components.csv", new)
    worksheet(folder / "review.csv", rows)
    (folder / "pairs.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf8"
    )
    summary = {
        "phase": "candidate pairs",
        "decision": "hold",
        "verified_pairs": 0,
        "reserved_sha256": prepare.RESERVED,
        "pairs": len(rows) // 2,
        "traces": len(rows),
        "component_pairs": len(new) // 2,
        "pairs_per_family": dict(families),
        "pairs_per_adapter": dict(Counter(r["adapter"] for r in rows if r["fault"])),
        "trace_sources": dict(Counter(r["source"] for r in rows)),
        "shared_save_path": ["holdout-41", "holdout-45"],
        "files": {
            str(p.as_posix()): fingerprint(p)
            for p in [
                component_pairs.CONTRASTS,
                Path("src/agentwatch/study/component_pairs.py"),
                Path("src/agentwatch/study/pair_bundle.py"),
                *(REPORTS / f"{name}.json" for name in MANIFESTS),
            ]
        },
        "artifacts": {
            name: fingerprint(folder / name)
            for name in ("pairs.jsonl", "components.csv", "review.csv")
        },
    }
    (folder / "manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    return summary


def verify(folder):
    names = load(folder / "sources.json")
    if names.keys() != set(SOURCES) or any(
        not name or name in (".", "..") or Path(name).name != name
        for name in names.values()
    ):
        raise ValueError("invalid preparation directories")
    sources = {k: folder.parent / name for k, name in names.items()}
    with TemporaryDirectory() as work:
        replay = Path(work) / "replay"
        summary = write_batch(replay, sources)
        for name in ("manifest.json", *summary["artifacts"]):
            if fingerprint(folder / name) != fingerprint(replay / name):
                raise ValueError(f"replay mismatch in {name}")
    return summary


def generate(sources):
    parents = {v.resolve().parent for v in sources.values()}
    if len(parents) != 1:
        raise ValueError("expected four sibling study directories")
    folder = parents.pop() / f"pairs-{uuid4().hex}"
    write_batch(folder, sources)
    (folder / "sources.json").write_text(
        json.dumps({k: v.name for k, v in sources.items()}, indent=2), encoding="utf8"
    )
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in SOURCES:
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    sources = {k: getattr(args, k) for k in SOURCES}
    if args.verify:
        if any(sources.values()):
            parser.error("verification uses the saved source references")
        folder = args.verify
    else:
        if not all(sources.values()):
            parser.error("supply --workflows, --propflow, --calendar and --recovery")
        folder = generate(sources)
    report = verify(folder)
    print(
        folder,
        report["pairs"],
        "candidate pairs, 0 independently verified. Decision: HOLD",
    )


if __name__ == "__main__":
    main()
