"""Replay the checked-in development judgments or collect a fresh local sample."""

import argparse
import json
from pathlib import Path
from random import Random
from uuid import uuid4

import httpx

from agentwatch.history import digest
from agentwatch.study.judge import (
    MODEL,
    OPTIONS,
    REVISION,
    RUBRIC,
    Judgment,
    score_all,
    validate,
)
from agentwatch.study.metrics import summarize
from agentwatch.study.mutations import assess, cases, spans
from agentwatch.study.review import calibrate, review_id, worksheet


def protocol():
    return [MODEL, REVISION, RUBRIC, OPTIONS, Judgment.model_json_schema()]


def collect(records, path):
    ordered = list(records)
    Random(83).shuffle(ordered)
    with path.open("x", encoding="utf8") as stream:
        for r, result in zip(ordered, score_all(ordered), strict=True):
            print(
                json.dumps(
                    {
                        "input": digest(spans(r["trace"])),
                        "judgment": result,
                        "protocol": digest(protocol()),
                    }
                ),
                file=stream,
                flush=True,
            )


def replay(records, path):
    stored = {}
    for line in path.read_text(encoding="utf8").splitlines():
        item = json.loads(line)
        key = item["input"]
        if key in stored or item["protocol"] != digest(protocol()):
            raise ValueError("judge protocol or input mismatch")
        result = item["judgment"]
        raw = {k: v for k, v in result.items() if k != "score"}
        checked = validate(json.dumps(raw))
        if checked != result and result != {
            "score": "incomplete",
            "reason": "missing_reference",
            "citations": [],
        }:
            raise ValueError("invalid judgment")
        stored[key] = result
    if set(stored) != {digest(spans(r["trace"])) for r in records}:
        raise ValueError("judge coverage mismatch")
    return stored


def evaluate(records, stored):
    rows = []
    for r in records:
        trace = r["trace"]
        state, rules = assess(r["group"], trace)
        judgment = stored[digest(spans(trace))]
        judge = judgment["score"]
        flag = (judge, judgment["reason"]) in {
            ("block", "consistent"),
            ("pass", "missing"),
        }
        hybrid = rules if rules != "pass" else judge
        text = (
            "pass"
            if trace["reply"].startswith(("Registered.", "Schedule reviewed."))
            else "incomplete"
        )
        rows.append(
            {
                "id": review_id(trace),
                "review_reason": "inconsistent_reason" if flag else None,
                "release": r["adapter"] + ("-changed" if r["fault"] else "-control"),
                **r,
                "scores": {
                    "text": text,
                    "state": state,
                    "rules": rules,
                    "judge": judge,
                    "hybrid": hybrid,
                },
            }
        )
    return rows


def report(rows, metrics):
    lines = [
        "# Development study",
        "",
        "Synthetic labels from 12 controlled pairs. Each row uses the same 24 traces. Human calibration is separate.",
        "",
        "| Method | Caught / 12 | Missed | False alarms / 12 | Clean passes | Abstentions |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for m, c in metrics["overall"].items():
        lines.append(
            f"| {m} | {c['tp']} | {c['fn'] + c['fault_abstentions']} | {c['fp']} | {c['tn']} | {c['fault_abstentions'] + c['clean_abstentions']} |"
        )
    lines.extend(
        [
            "",
            "## Disagreements between rules and the local model",
            "",
            "| Source | Injected fault | Rules | Qwen | Hybrid |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for r in rows:
        s = r["scores"]
        if s["rules"] != s["judge"]:
            family = r["family"] if r["fault"] else "none"
            lines.append(
                f"| {r['group']} | {family} | {s['rules']} | {s['judge']} | {s['hybrid']} |"
            )
    lines.extend(["", "## Reason codes needing review", ""])
    lines.extend(
        f"- {r['id']} | {r['group']} | {r['review_reason']}"
        for r in rows
        if r["review_reason"]
    )
    lines.extend(["", "## Duplicate delivery", ""])
    for r in rows:
        if r["group"] == "propflow-duplicate":
            lines.append(
                f"- Reply “{r['trace']['reply']}” with lead IDs {r['trace']['state']['leads']}. Text {r['scores']['text']}, state {r['scores']['state']}."
            )
    lines.extend(
        [
            "",
            "Only the deterministic runner controls CI. The model and hybrid are advisory. See [metrics](metrics.json) for paired counts and simulated release blocks.",
        ]
    )
    return "\n".join(lines) + "\n"


def run(folder, live=False, labels=(), resolution=None):
    records = list(cases())
    if len({review_id(r["trace"]) for r in records}) != len(records):
        raise ValueError("repeated review item")
    folder.mkdir(parents=True, exist_ok=True)
    source = Path("reports/m4/judge.jsonl")
    if live:
        source = folder / "judge.jsonl"
        collect(records, source)
    rows = evaluate(records, replay(records, source))
    metrics = summarize(rows)
    metrics["human"] = calibrate(rows, labels, resolution)
    metrics["reason_flags"] = [r["id"] for r in rows if r["review_reason"]]
    metrics["protocol"] = protocol()
    metrics["trace_hash"] = digest(records)
    worksheet(folder / "review.csv", records)
    (folder / "scores.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf8"
    )
    (folder / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n", encoding="utf8"
    )
    text = report(rows, metrics)
    (folder / "comparison.md").write_text(text, encoding="utf8")
    print(text.replace("“", '"').replace("”", '"'), folder, sep="\n")
    return 2 if metrics["human"]["unresolved"] else 0


def main():
    parser = argparse.ArgumentParser(description="Score the 12 development pairs only.")
    parser.add_argument(
        "--live", action="store_true", help="Use pinned local Ollama on port 11540"
    )
    parser.add_argument("--labels", type=Path, action="append", default=[])
    parser.add_argument("--resolution", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".agentwatch/studies"))
    args = parser.parse_args()
    try:
        return run(args.output / uuid4().hex, args.live, args.labels, args.resolution)
    except (OSError, httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        parser.exit(
            2,
            f"Study incomplete ({type(exc).__name__}). Check source files, review IDs and model revision.\n",
        )


if __name__ == "__main__":
    raise SystemExit(main())
