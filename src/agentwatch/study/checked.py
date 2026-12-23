"""Replay the expanded hybrid with deterministic checks and refit the residual judge."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from agentwatch.history import digest
from agentwatch.study import calibration as cal
from agentwatch.study import claims, expanded, followup
from agentwatch.study import evaluator as ev
from agentwatch.study import natural as nat


def decision_phrases(text):
    """Reduce explicit positional statements to the vocabulary checked by claims."""
    step = rf"({claims.STEP})"
    value = r"""['"]?([a-z_]+)['"]?"""
    patterns = [
        (
            rf"(?:the |the system's ){step} (route|action)(?: (?:recorded for (?:the|this) buyer|in (?:the|this) (?:lead history|sequence)|selected for the inquiry|taken in this batch of inquiries))? (?:was|is) (?:the )?{value}(?: route)?(?:, following [a-z_]+ and [a-z_]+)?",
            None,
        ),
        (
            rf"the {step} inquiry(?: in this batch)? (?:followed|received) the {value} route(?: according to the provided data)?",
            "route",
        ),
        (rf"the {step} inquiry's route(?: in the log)? was {value}", "route"),
        (
            rf"the workflow's {step} inquiry followed the route of {value} before proceeding to .+",
            "route",
        ),
    ]
    for pattern, field in patterns:
        if m := re.fullmatch(pattern, text):
            yield f"{m[1]} {field or m[2]}: {m.groups()[-1]}"
            return
    if m := re.fullmatch(
        rf"the workflow (?:chose|recorded) the (route|action)s? {value} for the {step} (?:inquiry|delivery)(?:, followed by .+)?",
        text,
    ):
        yield f"{m[3]} {m[1]}: {m[2]}"
    if m := re.fullmatch(
        rf"the system matched a contact on the {step} inquiry|the system's {step} action was to match a contact",
        text,
    ):
        yield f"{m[1] or m[2]} action: matched_contact"


def guard(rules, trace, *, reply_required=True):
    decision, result = claims.guard(rules, trace, reply_required=reply_required)
    if decision != "pass" or not trace.get("reply"):
        return decision, result
    state = trace["state"]
    observed = state.get("observed", state)
    if "routes" not in observed:
        return decision, result
    sentences = re.split(r"\.\s+|[;\n]", trace["reply"].lower())
    for sentence in sentences:
        for phrase in decision_phrases(sentence.strip().removesuffix(".")):
            extra = claims.check(dict(trace, reply=phrase))
            if extra["status"] == "incomplete":
                return "incomplete", extra
            for finding in extra["checks"]:
                if finding not in result["checks"]:
                    result["checks"].append(finding)
    # Only an explicit refusal about the requested position constitutes an omission.
    request = trace["request"].lower()
    for field in ("action", "route"):
        history = observed.get(field + "s", [])
        if not history or not re.search(rf"\b{field}\b", request):
            continue
        if not re.search(r"\b(?:final|last|latest)\b", request):
            continue
        if any(
            x["field"] == field and x.get("step") == len(history)
            for x in result["checks"]
        ):
            continue
        if re.search(
            r"\b(?:uncertain which|cannot (?:tell|determine) which) [^.!?]{0,60}\b(?:final|last) (?:delivery|inquiry)\b",
            trace["reply"].lower(),
        ):
            deliveries = state.get("input", {}).get("deliveries")
            if not deliveries or len(history) != len(deliveries):
                return "incomplete", {"status": "incomplete", "checks": []}
            result["checks"].append(
                claims.compare("omitted_final_" + field, None, history[-1])
            )
    if result["checks"]:
        result["status"] = (
            "matched" if all(x["match"] for x in result["checks"]) else "block"
        )
    return ("block" if result["status"] == "block" else decision), result


def replay(rows):
    updated = []
    decisions = {}
    for row in rows:
        rules, finding = guard(row["rules"], row["trace"])
        verdict = ev.combine(rules, row["hybrid_advisory"])
        updated.append(dict(row, rules=rules, hybrid_advisory=verdict))
        decisions[row["id"]] = {
            "group": row["group"],
            "before": row["hybrid_advisory"],
            "after": verdict,
            **finding,
        }
    return updated, decisions


def artifact(rows, review=None):
    updated, decisions = replay(rows)
    report = expanded.summarize(updated, review)
    return {
        **report,
        "source": digest(rows),
        "checks": nat.fingerprint(claims.__file__),
        "implementation": nat.fingerprint(Path(__file__)),
        "prior_hybrid": expanded.summarize(rows, review)["raw"]["hybrid_advisory"],
        "coverage": dict(Counter(v["status"] for v in decisions.values())),
        "decisions": decisions,
    }


class Checked(cal.Calibrated):
    """Only an independent fit can enable selective model decisions on new groups."""

    def __init__(self, base, extra, review, saved):
        rows = expanded.load(base, extra)
        fitted = artifact(rows, review)
        if not review or fitted != json.loads(saved.read_text(encoding="utf8")):
            raise ValueError("independent checked calibration unavailable or changed")
        self.bins = fitted["bins"]
        self.groups = {r["group"] for r in rows}
        self.ids = {r["id"] for r in rows}

    def evaluate(self, client, group, trace, rules, *, reply_required=True):
        rules, finding = guard(rules, trace, reply_required=reply_required)
        result = super().evaluate(
            client, group, trace, rules, reply_required=reply_required
        )
        result["evidence"]["deterministic_claims"] = finding
        return result


def diagnostic(folder):
    from agentwatch.study import decisions

    split = json.loads((folder / "protocol.json").read_text(encoding="utf8"))["split"]
    rows = (
        decisions.verify(folder) if split == "decisions-v1" else followup.verify(folder)
    )
    findings = [
        {
            "id": r["id"],
            "group": r["group"],
            "variant": r["variant"],
            **guard("pass", r["trace"])[1],
        }
        for r in rows
    ]
    return {
        "source": digest(rows),
        "implementation": nat.fingerprint(Path(__file__)),
        "checks": nat.fingerprint(claims.__file__),
        "coverage": dict(Counter(v["status"] for v in findings)),
        "findings": findings,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("extra", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--followup", type=Path)
    parser.add_argument("--adjudicated", type=Path)
    parser.add_argument("--attest-independent-human", action="store_true")
    args = parser.parse_args()
    if bool(args.adjudicated) != args.attest_independent_human:
        parser.error(
            "supply both a resolved worksheet and independent human attestation"
        )
    report = artifact(expanded.load(args.base, args.extra), args.adjudicated)
    if args.followup:
        nat.write(args.followup / "diagnostic.json", diagnostic(args.followup))
    nat.write(args.output, report)
