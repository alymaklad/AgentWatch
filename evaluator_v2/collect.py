"""Cache one extraction per unique visible input. Never send a label or state."""

import argparse
import csv
import json
from pathlib import Path

import httpx

from agentwatch.history import digest
from agentwatch.study import decisions, followup, natural

from . import extract

ROOT = Path(".agentwatch/studies")


def records(split):
    if split == "pilot":
        for mod, folder in (
            (natural, "natural-pilot-v1"),
            (followup, "natural-followup-v1"),
            (decisions, "decisions-v1"),
        ):
            for r in mod.verify(ROOT / folder):
                yield r["id"], r["trace"]
    elif split == "comparison":
        path = ROOT / "validation-v1" / "review-by-run.csv"
        receipt = json.loads(
            Path("reports/m6/validation-receipt.json").read_text(encoding="utf8")
        )
        if digest(path.read_bytes().decode("utf8")) != receipt["review_by_run"]:
            raise ValueError("changed comparison worksheet")
        with path.open(encoding="utf8", newline="") as f:
            for r in csv.DictReader(f):
                yield (
                    r["id"],
                    {
                        k: json.loads(r[col])
                        for k, col in zip(
                            ("request", "state", "audit", "retry", "reply"),
                            (
                                "S1_request",
                                "S2_state",
                                "S3_audit",
                                "S4_timing",
                                "S5_reply",
                            ),
                            strict=True,
                        )
                    },
                )
    else:
        raise ValueError("unknown split")


def inputs(split):
    rows = dict(records(split))
    if len(rows) != {"pilot": 60, "comparison": 48}[split]:
        raise ValueError("missing or repeated IDs")
    return rows


def run(split, folder):
    rows = inputs(split)
    protocol = extract.protocol()
    cache = {}
    with httpx.Client(base_url=natural.HOST, trust_env=False, timeout=90) as client:
        natural.check_model(client, extract.MODEL, extract.REVISION)
        folder.mkdir(parents=True, exist_ok=False)
        natural.write(folder / "protocol.json", protocol)
        with (folder / "cache.jsonl").open("x", encoding="utf8") as output:
            for row in rows.values():
                data = extract.payload(row["request"], row["reply"])
                key = extract.key(data)
                if key not in cache:
                    value = extract.extract(client, data)
                    cache[key] = value
                    output.write(json.dumps([key, value]) + "\n")
                    output.flush()
                    print(len(cache), value.get("error", "ok"), flush=True)
    natural.write(
        folder / "manifest.json",
        {
            "split": split,
            "inputs": digest(rows),
            "protocol": digest(protocol),
            "cache": digest(cache),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["pilot", "comparison"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    run(args.split, args.folder)
