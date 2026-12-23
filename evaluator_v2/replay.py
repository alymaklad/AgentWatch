"""Run V2 against a saved extraction cache. Keep references outside the evaluator."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from agentwatch.history import digest
from agentwatch.study import natural
from agentwatch.study.metrics import matrix

from . import collect, extract, verify


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def csv_rows(name):
    with Path("reports/m6", name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def replay(folder):
    manifest = read(folder / "manifest.json")
    split = manifest["split"]
    rows = collect.inputs(split)
    pairs = list(
        map(
            json.loads, (folder / "cache.jsonl").read_text(encoding="utf8").splitlines()
        )
    )
    cache = dict(pairs)
    if (
        len(cache) != len(pairs)
        or manifest
        != {
            "split": split,
            "inputs": digest(rows),
            "protocol": digest(extract.protocol()),
            "cache": digest(cache),
        }
        or read(folder / "protocol.json") != extract.protocol()
    ):
        raise ValueError("changed inputs, extractor or cache")
    scores = {}
    for key, t in rows.items():
        data = extract.payload(t["request"], t["reply"])
        scores[key] = verify.evaluate(t, cache[extract.key(data)])
    summary = {
        "split": split,
        "manifest": manifest,
        "verifier": natural.fingerprint(verify.__file__),
        "runs": len(rows),
        "unique_inputs": len(cache),
        "scores": dict(Counter(x["score"] for x in scores.values())),
        "reasons": dict(Counter(x["reason"] for x in scores.values())),
    }
    if split == "comparison":
        old = csv_rows("validation-comparison.csv")
        if len(old) != len(rows) or {r["id"] for r in old} != rows.keys():
            raise ValueError("reference mismatch")
        summary["methods"] = {
            m: matrix(
                (
                    r["review"] == "fail",
                    r["hybrid"] if m == "V1" else scores[r["id"]]["score"],
                )
                for r in old
            )
            for m in ("V1", "V2")
        }
        summary["decisions"] = [
            {
                **{k: r[k] for k in ["task", "variant", "id", "review", "hybrid"]},
                "v2": scores[r["id"]]["score"],
                "reason": scores[r["id"]]["reason"],
            }
            for r in old
        ]
    return summary, scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    summary, scores = replay(args.folder)
    for name, data in [("summary", summary), ("checks", scores)]:
        path = args.folder / (name + ".json")
        if path.exists():
            if read(path) != data:
                raise ValueError("replay changed")
        else:
            natural.write(path, data)
    print(summary["scores"], summary["reasons"], summary.get("methods", ""))
