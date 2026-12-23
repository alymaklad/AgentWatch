"""Pair trials by identity, independent of completion order."""

import json

CODES = {"pass": 0, "block": 1, "incomplete": 2}
CHANGES = {
    ("pass", "pass"): "stable_pass",
    ("pass", "block"): "regression",
    ("block", "pass"): "recovery",
    ("block", "block"): "persistent_failure",
}


def index(rows):
    result = {}
    for row in rows:
        key = (row["case_id"], row["repeat"])
        if key in result:
            raise ValueError("duplicate trial key")
        result[key] = row
    return result


def pair(baseline, candidate, required=()):
    left, right = index(baseline), index(candidate)
    pairs = []
    for key in sorted(set(left) | set(right) | set(required)):
        before, after = left.get(key), right.get(key)
        states = tuple(r["gate"] if r else "absent" for r in (before, after))
        change = "unpaired" if "absent" in states else CHANGES.get(states, "incomplete")
        reasons = []
        for role, row in [("baseline", before), ("candidate", after)]:
            if not row:
                reasons.append(f"{role} absent")
            else:
                reasons.extend(f"{role} {issue}" for issue in row["issues"])
        pairs.append(
            {
                "case_id": key[0],
                "repeat": key[1],
                "baseline": states[0],
                "candidate": states[1],
                "change": change,
                "reasons": reasons,
            }
        )
    changes = {p["change"] for p in pairs}
    if not pairs or changes & {"unpaired", "incomplete"}:
        return "incomplete", pairs
    if changes & {"regression", "persistent_failure"}:
        return "block", pairs
    return "pass", pairs


def export(folder, summary, rows):
    folder.mkdir(parents=True, exist_ok=True)
    code = CODES[summary["gate"]]
    summary.update(schema_version=3, exit_code=code)
    lines = [
        f"# AgentWatch | {summary['gate'].upper()} (exit {code})",
        "",
        f"Run `{folder.name}`",
        "",
    ]
    if "sources" in summary:
        lines.extend(
            [
                f"Baseline {summary['sources'][0]} vs candidate {summary['sources'][1]}",
                "",
            ]
        )
    for p in summary.get("pairs", []):
        detail = " / ".join(p["reasons"])
        lines.append(
            f"- {p['case_id']} #{p['repeat']} | {p['baseline']} -> {p['candidate']} | {p['change']} {detail}".rstrip()
        )
    if "sources" in summary:
        lines.extend(["", "See [trial evidence](cases.jsonl) for the full timelines."])
        return write_reports(folder, summary, rows, lines)
    for r in rows:
        name = r.get("side", r["role"])
        label = r.get("variant", r.get("revision", "")[:10])
        lines.extend(
            ["", f"## {r['case_id']} #{r['repeat']} {name} ({label}) | {r['gate']}", ""]
        )
        if "reply" in r:
            lines.append(f"Reply: {r['reply'] or 'unavailable'}")
            for check in r["checks"]:
                details = " ".join(filter(None, [check["reason"], *check["evidence"]]))
                lines.append(
                    f"- {check['rule']}: {check['verdict']} {details}".rstrip()
                )
            lines.append(
                "Timeline: "
                + " -> ".join(
                    f"{e['seq']} {e['kind']} {e['detail']}" for e in r["events"]
                )
            )
        else:
            data = r["observed"]
            if "leads" in data:
                lines.append(
                    f"Leads {data['leads']}, actions {data['actions']}, inbox {data['inbox']}"
                )
            elif data:
                lines.append(
                    f"Schedule blocked by {data['conflicts']}"
                    if data["conflicts"]
                    else "Schedule clear"
                )
            lines.extend(f"- {issue}" for issue in r["issues"])
    return write_reports(folder, summary, rows, lines)


def write_reports(folder, summary, rows, lines):
    markdown = "\n".join(lines) + "\n"
    files = {
        "cases.jsonl": "".join(json.dumps(row) + "\n" for row in rows),
        "comparison.md": markdown,
        "summary.json": json.dumps(summary, indent=2) + "\n",
    }
    for name, content in files.items():
        temp = folder / (name + ".tmp")
        temp.write_text(content, encoding="utf8")
        temp.replace(folder / name)
    print(markdown, folder, sep="\n")
    return summary["exit_code"]
