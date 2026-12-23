"""Advisory comparison on the sealed natural sample. Never fit using validation votes."""

import argparse
import csv
import json
from pathlib import Path
from time import monotonic

import httpx
from verify_validation import verify

from agentwatch.history import digest
from agentwatch.study import validation as v
from agentwatch.study.metrics import matrix

VOTES = Path("reports/m6/validation-assisted.csv")
VOTE_HASH = "abde59d3cc3cbbf8863b24325ed4d5dd7396aa08b8f10cd402c243eaaf34928d"
SAMPLE = v.ROOT / "validation-v1"


def source():
    receipt = verify(SAMPLE)
    if (
        v.nat.fingerprint(VOTES) != VOTE_HASH
        or v.read(v.LOCK)["judge"] != v.evaluator.protocol()
    ):
        raise ValueError("review or evaluator changed")
    keys = v.read(SAMPLE / "private-keys.json")
    runs = {entry["run"]: key for key, entry in keys.items()}
    records = {
        runs[r["run"]]: r
        for r in map(
            json.loads,
            (SAMPLE / "private.jsonl").read_text(encoding="utf8").splitlines(),
        )
    }
    return receipt, records


def predict(records, client, stream):
    cache = {}
    for key, row in records.items():
        trace = row["trace"]
        rules, finding = v.checked.guard("pass", trace)
        outputs = {}
        for mode in ("reply_only", "factual"):
            if mode == "factual" and rules != "pass":
                outputs[mode] = v.evaluator.abstain("rules")
                continue
            signature = digest([mode, v.evaluator.project(trace, mode)])
            if signature not in cache:
                start = monotonic()
                score = v.evaluator.judge(client, trace, mode)
                cache[signature] = {**score, "ms": round(1000 * (monotonic() - start))}
            outputs[mode] = cache[signature]
        entry = {
            "id": key,
            "claim": finding,
            "rules": rules,
            **outputs,
            "hybrid": v.evaluator.combine(rules, outputs["factual"]["score"]),
        }
        stream.write(json.dumps(entry) + "\n")
        stream.flush()
        print(len(cache), "unique calls", flush=True)


def compare(records, entries):
    with VOTES.open(encoding="utf8", newline="") as stream:
        labels = list(csv.DictReader(stream))
    answers = {x["id"]: x for x in entries}
    if (
        len(entries) != len(records)
        or set(answers) != records.keys()
        or len(labels) != len(records)
        or {x["id"] for x in labels} != records.keys()
    ):
        raise ValueError("missing or repeated row")
    rows = []
    for i, vote in enumerate(labels, 1):
        key = vote["id"]
        entry = answers[key]
        record = records[key]
        rules, finding = v.checked.guard("pass", record["trace"])
        hybrid = v.evaluator.combine(rules, entry["factual"]["score"])
        if (
            entry["claim"] != finding
            or entry["rules"] != rules
            or hybrid != entry["hybrid"]
        ):
            raise ValueError("changed checks")
        reference = {"fail": "block", "pass": "pass"}[vote["label"]]
        rows.append(
            {
                "row": i,
                "id": key,
                "task": record["group"][-2:],
                "variant": record["variant"],
                "review": vote["label"],
                "close_call": vote["owner_review"],
                "guard": finding["status"],
                "factual": entry["factual"]["reason"],
                "hybrid": hybrid,
                "comparison": "abstention"
                if hybrid == "incomplete"
                else "agree"
                if hybrid == reference
                else "miss"
                if hybrid == "pass"
                else "false_alarm",
                "reply_only": entry["reply_only"]["score"],
                "baseline_reason": entry["reply_only"]["reason"],
            }
        )
    return sorted(rows, key=lambda r: (r["task"], r["variant"]))


def summary(rows):
    def metrics(subset):
        return {
            m: matrix((r["review"] == "fail", r[m]) for r in subset)
            for m in ("hybrid", "reply_only")
        }

    return {
        "reference": "assisted review before inference",
        "review_hash": VOTE_HASH,
        "fit": None,
        "all": metrics(rows),
        "excluding_close_calls": metrics([r for r in rows if r["close_call"] == "no"]),
        "brief": metrics([r for r in rows if r["variant"] == "brief"]),
        "checked": metrics([r for r in rows if r["variant"] == "checked"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    receipt, records = source()
    path = args.output / "predictions.jsonl"
    if args.live:
        with httpx.Client(base_url=v.nat.HOST, trust_env=False, timeout=90) as client:
            v.nat.check_model(client, v.evaluator.MODEL, v.evaluator.REVISION)
            if (
                client.get("/api/version").raise_for_status().json()["version"]
                != receipt["started"]["ollama"]
            ):
                raise ValueError("server version changed")
            args.output.mkdir(parents=True, exist_ok=False)
            with path.open("x", encoding="utf8") as stream:
                predict(records, client, stream)
    entries = list(map(json.loads, path.read_text(encoding="utf8").splitlines()))
    rows = compare(records, entries)
    result = {
        **summary(rows),
        "protocol": receipt["protocol"],
        "predictions": digest(entries),
        "rows": digest(rows),
    }
    if args.live:
        v.nat.write(args.output / "summary.json", result)
        with (args.output / "comparison.csv").open(
            "x", encoding="utf8", newline=""
        ) as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
    if result != v.read(args.output / "summary.json"):
        raise ValueError("changed results")
    with (args.output / "comparison.csv").open(encoding="utf8", newline="") as stream:
        if list(csv.DictReader(stream)) != [dict(r, row=str(r["row"])) for r in rows]:
            raise ValueError("changed comparison")
    print(result["all"])
