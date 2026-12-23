"""Reproduce the development comparison using private frozen extraction caches."""

import json
from collections import Counter
from pathlib import Path

from agentwatch.history import digest
from agentwatch.study import natural
from agentwatch.study.metrics import matrix
from evaluator_v2 import collect, extract, replay
from scripts import compare_candidates as frozen

from . import verify

REPORT = Path("reports/m6/evaluator-v3/candidate-replay.json")


def summarize(inputs, raw, baseline, labels):
    outputs = {k: verify.evaluate(t, raw[k]) for k, t in inputs.items()}
    if outputs.keys() != baseline.keys() or (
        labels and outputs.keys() != labels.keys()
    ):
        raise ValueError("unmatched records")
    current = {k: v["score"] for k, v in outputs.items()}
    result = {
        "runs": len(current),
        "scores": dict(Counter(current.values())),
        "previously_undecided": [
            {"id": k, "score": current[k], "reason": outputs[k]["reason"]}
            for k in current
            if baseline[k] == "incomplete"
        ],
        "changes": [
            {"id": k, "v2": baseline[k], "v3": s, "reason": outputs[k]["reason"]}
            for k, s in current.items()
            if baseline[k] != s
        ],
    }
    if labels:
        result["metrics"] = {
            name: matrix((labels[k] == "fail", s) for k, s in scores.items())
            for name, scores in [("v2", baseline), ("v3", current)]
        }
    return result


def earlier(folder):
    summary, old = replay.replay(folder)
    split = summary["split"]
    if summary != replay.read(frozen.REPORT / f"candidate-{split}.json"):
        raise ValueError("changed candidate baseline")
    inputs = collect.inputs(split)
    cache = dict(
        map(
            json.loads, (folder / "cache.jsonl").read_text(encoding="utf8").splitlines()
        )
    )
    raw = {
        k: cache[extract.key(extract.payload(t["request"], t["reply"]))]
        for k, t in inputs.items()
    }
    return summarize(
        inputs,
        raw,
        {k: r["score"] for k, r in old.items()},
        {r["id"]: r["review"] for r in summary.get("decisions", [])},
    )


def latest():
    frozen.report()
    samples = frozen.records()
    rows = frozen.read_csv(frozen.REPORT / "validation-comparison.csv")
    approvals = frozen.read_csv(frozen.REPORT / "validation-approvals.csv")
    expected = [
        (r["id"], r["task"], r["variant"], r["review"])
        for r in rows
        if r["close_call"] == "yes"
    ]
    if len(expected) != 6 or expected != [
        (r["id"], r["task"], r["variant"], r["approved_label"]) for r in approvals
    ]:
        raise ValueError("approval mismatch")
    entries = map(json.loads, frozen.PRED.read_text(encoding="utf8").splitlines())
    return summarize(
        {k: r["trace"] for k, r in samples.items()},
        {r["id"]: r["raw"] for r in entries},
        {r["id"]: r["v2"] for r in rows},
        {r["id"]: r["review"] for r in rows},
    )


def run():
    from . import challenge, language

    probes = challenge.run()
    before = replay.read(REPORT.parent / "challenge-before.json")
    if any(probes[k] != before[k] for k in ("binding", "outputs")):
        raise ValueError("changed challenge extraction")
    return {
        "status": "development only",
        "verifier": natural.fingerprint(verify.__file__),
        "language": natural.fingerprint(language.__file__),
        "challenge": probes,
        "extractor": digest(extract.protocol()),
        "second_sample": latest(),
        "first_sample": earlier(collect.ROOT / "v2-comparison-01"),
        "pilot": earlier(collect.ROOT / "v2-pilot-02"),
    }


if __name__ == "__main__":
    result = run()
    if not REPORT.exists():
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        with REPORT.open("x", encoding="utf8") as f:
            print(json.dumps(result, indent=2), file=f)
    if result != replay.read(REPORT):
        raise ValueError("development results changed")
    for k in ("second_sample", "first_sample", "pilot"):
        print(k, result[k]["scores"], len(result[k]["changes"]), "changes")
