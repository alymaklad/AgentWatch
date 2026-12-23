"""Advisory replay on the sealed third sample. Never fit from these labels."""

import argparse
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
from evaluator_v3 import validation as v
from evaluator_v3 import verify as third
from scripts.compare_candidates import indexed, outcome, read_csv, write_csv

SOURCE = v.FOLDER
OUTPUT = SOURCE.parent / "v3-advisory-01"
REPORT = Path("reports/m6/evaluator-v3")
PRED = OUTPUT / "predictions.jsonl"
HASH = "f929e6ee9cce6081e806886eff81841382d6c6e7c2728fb9214ddbd654de8f9c"
MODELS = ("v1", "v2", "v3")


def records():
    if v.read(first.LOCK)["judge"] != ev.protocol():
        raise ValueError("V1 changed")
    if v.verify(SOURCE) != v.read(REPORT / "candidate-receipt.json")["collection"]:
        raise ValueError("sample changed")
    rows = map(
        json.loads, (SOURCE / "private.jsonl").read_text(encoding="utf8").splitlines()
    )
    return {digest([r["run"], r["id"]])[:24]: r for r in rows}


def predict():
    samples = records()
    OUTPUT.mkdir(exist_ok=False)
    cache = {}
    factual = {}
    with httpx.Client(base_url=nat.HOST, trust_env=False, timeout=90) as client:
        if (
            client.get("/api/version").raise_for_status().json()["version"]
            != v.read(v.LOCK)["ollama"]
        ):
            raise ValueError("server version changed")
        for mod in (ev, extract):
            nat.check_model(client, mod.MODEL, mod.REVISION)
        with (OUTPUT / "v1.jsonl").open("x", encoding="utf8") as f:
            for key, r in samples.items():
                t = r["trace"]
                rules, _ = checked.guard("pass", t)
                factual[key] = ev.abstain("rules")
                if rules == "pass":
                    sig = digest(ev.project(t, "factual"))
                    if sig not in cache:
                        cache[sig] = ev.judge(client, t, "factual")
                    factual[key] = cache[sig]
                print(
                    json.dumps({"id": key, "factual": factual[key]}), file=f, flush=True
                )
        print("V1 complete", flush=True)
        cache.clear()
        with PRED.open("x", encoding="utf8") as f:
            for key, r in samples.items():
                t = r["trace"]
                data = extract.payload(t["request"], t["reply"])
                sig = extract.key(data)
                if sig not in cache:
                    cache[sig] = extract.extract(client, data)
                print(
                    json.dumps({"id": key, "factual": factual[key], "raw": cache[sig]}),
                    file=f,
                    flush=True,
                )
        print("Shared extraction complete")


def classify(label, score):
    if label == "insufficient":
        return "unresolved"
    return outcome(label, score)


def flagged(row):
    return row["close_call"] == "yes" or any(
        row[m + "_result"] != "agree" for m in MODELS
    )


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
        three = third.evaluate(t, pred["raw"])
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
                "v3": three["score"],
                "v3_reason": three["reason"],
                "v3_result": classify(label, three["score"]),
                "v1_result": classify(label, one),
                "v2_result": classify(label, two["score"]),
                "guard": guard["status"],
                "v1_factual": pred["factual"]["reason"],
                "v2_reason": two["reason"],
            }
        )
    return rows


def summary(rows):
    def metrics(subset):
        return {
            model: matrix(
                (r["review"] == "fail", r[model])
                for r in subset
                if r["review"] != "insufficient"
            )
            for model in MODELS
        }

    result = {
        "decidable": metrics(rows),
        "insufficient": [r["id"] for r in rows if r["review"] == "insufficient"],
        "excluding_close_calls": metrics([r for r in rows if r["close_call"] == "no"]),
    }
    for field in ("variant", "adapter"):
        result[field] = {
            x: metrics([r for r in rows if r[field] == x])
            for x in sorted({r[field] for r in rows})
        }
    return result


def report(save=False):
    samples = records()
    votes = read_csv(REPORT / "validation-assisted.csv")
    if digest(votes) != HASH:
        raise ValueError("review changed")
    entries = list(map(json.loads, PRED.read_text(encoding="utf8").splitlines()))
    rows = compare(samples, entries, votes)
    result = dict(
        reference="assisted review before inference",
        review=HASH,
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
    print(result["decidable"])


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
