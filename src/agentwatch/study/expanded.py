"""Calibrate on the original M4 pairs plus verified factual contrasts."""

import argparse
import json
from pathlib import Path

from agentwatch.history import digest
from agentwatch.runner import workflows
from agentwatch.study import calibration as cal
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat
from agentwatch.study.contrasts import pairs


def load(base, extra):
    def read(name):
        return json.loads((extra / name).read_text(encoding="utf8"))

    original = cal.load_run(base)
    rows = pairs(read("states.json"))
    outputs = read("predictions.json")
    if read("manifest.json") != {
        "protocol": digest(ev.protocol()),
        "pins": workflows.PINS,
        "rows": digest(rows),
        "predictions": digest(outputs),
        "worksheet": nat.fingerprint(extra / "review.csv"),
    } or set(outputs) != {r["id"] for r in rows}:
        raise ValueError("changed contrast run")
    for r in rows:
        out = outputs[r["id"]]
        r["reply_only"] = out["reply_only"]["score"]
        r["hybrid_advisory"] = ev.combine(r["rules"], out["factual"]["score"])
    combined = original + rows
    if len({r["id"] for r in combined}) != len(combined) or len(
        {r["group"] for r in combined}
    ) * 2 != len(combined):
        raise ValueError("overlapping development data")
    return combined


def summarize(rows, review=None):
    labels = (
        cal.reviewed(rows, review)
        if review
        else {r["id"]: "fail" if r["fault"] else "pass" for r in rows}
    )
    extra = [r for r in rows if r["group"].startswith("contrast-")]
    return {
        "reference": "attested human adjudication"
        if review
        else "design rehearsal only",
        "review": nat.fingerprint(review) if review else None,
        "protocol": digest(ev.protocol()),
        "policy": cal.POLICY,
        "run": digest(rows),
        "groups": len({r["group"] for r in rows}),
        "new_pairs_raw": cal.analyze(extra, labels)["raw"],
        **cal.analyze(rows, labels),
    }


class Expanded(cal.Calibrated):
    def __init__(self, base, extra, review, saved):
        rows = load(base, extra)
        fitted = summarize(rows, review)
        if not review or fitted != json.loads(saved.read_text(encoding="utf8")):
            raise ValueError("independent expanded calibration unavailable or changed")
        self.bins = fitted["bins"]
        self.groups = {r["group"] for r in rows}
        self.ids = {r["id"] for r in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("extra", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--adjudicated", type=Path)
    parser.add_argument("--attest-independent-human", action="store_true")
    args = parser.parse_args()
    if bool(args.adjudicated) != args.attest_independent_human:
        parser.error(
            "supply both the resolved worksheet and independent human attestation"
        )
    nat.write(args.output, summarize(load(args.base, args.extra), args.adjudicated))
