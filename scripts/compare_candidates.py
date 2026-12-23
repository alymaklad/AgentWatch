"""Advisory comparison on the second validation sample only."""

import argparse
import csv
import json
from pathlib import Path

import httpx

from agentwatch.history import digest
from agentwatch.study import checked
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat
from agentwatch.study import validation as first
from agentwatch.study.metrics import matrix
from evaluator_v2 import extract, verify
from evaluator_v2 import validation as v

SOURCE = Path(".agentwatch/studies/v2-validation-01")
OUTPUT = SOURCE.parent / "v2-advisory-01"
REPORT = Path("reports/m6/evaluator-v2")
PRED = OUTPUT / "predictions.jsonl"
VOTE_HASH = "e06faf1fa02c8a8b10bebfc1d8b90054cfbff134463d6fa3954fd3261fa6c3d1"


def records():
    if v.read(first.LOCK)["judge"] != ev.protocol():
        raise ValueError("V1 protocol changed")
    if v.verify(SOURCE) != v.read(REPORT / "candidate-receipt.json")["collection"]:
        raise ValueError("collection differs from receipt")
    rows = [
        json.loads(s)
        for s in (SOURCE / "private.jsonl").read_text(encoding="utf8").splitlines()
    ]
    return {digest([r["run"], r["id"]])[:24]: r for r in rows}


def predict():
    samples = records()
    OUTPUT.mkdir(exist_ok=True)
    cache = {}
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        if (
            client.get("/api/version").raise_for_status().json()["version"]
            != v.read(SOURCE / "started.json")["ollama"]
        ):
            raise ValueError("server version changed")
        for module in (ev, extract):
            nat.check_model(client, module.MODEL, module.REVISION)
        with PRED.open("x", encoding="utf8") as out:
            for i, (key, r) in enumerate(samples.items(), 1):
                t = r["trace"]
                rules, _ = checked.guard("pass", t)
                factual = ev.abstain("rules")
                if rules == "pass":
                    sig = digest(["v1", ev.project(t, "factual")])
                    if sig not in cache:
                        cache[sig] = ev.judge(client, t, "factual")
                    factual = cache[sig]
                data = extract.payload(t["request"], t["reply"])
                sig = digest(["v2", data])
                if sig not in cache:
                    cache[sig] = extract.extract(client, data)
                entry = {"id": key, "factual": factual, "raw": cache[sig]}
                print(json.dumps(entry), file=out, flush=True)
                print(i, flush=True)


def read_csv(path):
    with path.open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(rows, samples):
    result = {r["id"]: r for r in rows}
    if len(rows) != len(result) or result.keys() != samples.keys():
        raise ValueError("missing, unexpected or duplicate ID")
    return result


def outcome(label, score):
    if score == "incomplete":
        return "undecided"
    if score == {"pass": "pass", "fail": "block"}[label]:
        return "agree"
    return "miss" if score == "pass" else "false_alarm"


def compare(samples, entries, votes):
    predictions = indexed(entries, samples)
    review = indexed(votes, samples)
    rows = []
    for key, r in samples.items():
        t = r["trace"]
        pred = predictions[key]
        rules, guard = checked.guard("pass", t)
        one = ev.combine(rules, pred["factual"]["score"])
        two = verify.evaluate(t, pred["raw"])
        vote = review[key]
        label = vote["label"]
        rows.append(
            {
                "task": r["group"][-2:],
                "variant": r["variant"],
                "adapter": r["adapter"],
                "id": key,
                "review": label,
                "close_call": vote["close_call"],
                "v1": one,
                "v2": two["score"],
                "v1_result": outcome(label, one),
                "v2_result": outcome(label, two["score"]),
                "guard": guard["status"],
                "v1_factual": pred["factual"]["reason"],
                "v2_reason": two["reason"],
            }
        )
    return rows


def summary(rows):
    def metrics(subset):
        return {
            model: matrix((r["review"] == "fail", r[model]) for r in subset)
            for model in ("v1", "v2")
        }

    result = {
        "all": metrics(rows),
        "excluding_close_calls": metrics([r for r in rows if r["close_call"] == "no"]),
    }
    for field in ("variant", "adapter"):
        result[field] = {
            x: metrics([r for r in rows if r[field] == x])
            for x in sorted({r[field] for r in rows})
        }
    return result


def flagged(r):
    return (
        r["close_call"] == "yes"
        or r["v1_result"] != "agree"
        or r["v2_result"] != "agree"
    )


def write_csv(path, rows):
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def report(save=False):
    samples = records()
    votes = read_csv(REPORT / "validation-assisted.csv")
    if digest(votes) != VOTE_HASH:
        raise ValueError("review changed")
    entries = list(map(json.loads, PRED.read_text(encoding="utf8").splitlines()))
    rows = compare(samples, entries, votes)
    result = dict(
        reference="assisted review before inference",
        review=VOTE_HASH,
        collection=v.read(REPORT / "candidate-receipt.json")["collection"]["binding"],
        predictions=digest(entries),
        rows=digest(rows),
        **summary(rows),
    )
    table = REPORT / "validation-comparison.csv"
    totals = REPORT / "validation-results.json"
    if save:
        evidence = indexed(read_csv(SOURCE / "review-by-run.csv"), samples)
        reasons = indexed(votes, samples)
        queue = []
        for row in rows:
            if flagged(row):
                key = row["id"]
                spans = {k: v for k, v in evidence[key].items() if k.startswith("S")}
                queue.append(
                    {
                        **row,
                        "reason": reasons[key]["reason"],
                        **spans,
                        "owner_label": "",
                        "owner_reason": "",
                    }
                )
        write_csv(OUTPUT / "owner-review.csv", queue)
        write_csv(table, rows)
        with totals.open("x", encoding="utf8") as out:
            print(json.dumps(result, indent=2), file=out)
    if result != v.read(totals) or rows != read_csv(table):
        raise ValueError("comparison changed")
    print(result["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--predict", action="store_true")
    mode.add_argument("--save", action="store_true")
    args = parser.parse_args()
    if args.predict:
        predict()
    else:
        report(args.save)
