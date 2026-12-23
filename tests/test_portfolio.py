"""Check the offline portfolio against saved evidence without a model or adapters."""

import json
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path("portfolio")
M3 = Path("reports/m3")
STUDY = Path("reports/m6/aw18/phase3")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.recording = False
        self.traces = ""
        self.cells = []

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        assert not props.get("src")
        assert props.get("href", "#").startswith("#")
        self.recording = props.get("id") == "traces"

    def handle_endtag(self, tag):
        self.recording = False

    def handle_data(self, data):
        if self.recording:
            self.traces += data
        if self.lasttag == "td" and data.strip():
            self.cells.append(data.strip())


def project(row):
    effects = row["effects"]
    return {
        "gate": row["gate"],
        "reply": row["reply"],
        "effects": None if effects is None else [e["record_id"] for e in effects],
        "events": [[e[k] for k in ("seq", "kind", "detail")] for e in row["events"]],
    }


def test_recorded_comparisons():
    page = Page()
    page.feed((ROOT / "index.html").read_text(encoding="utf8"))
    baseline, *candidates = json.loads(page.traces)
    assert len(candidates) == 3
    for i, name in enumerate(("duplicate", "fixed", "missing")):
        folder = M3 / name
        rows = [
            json.loads(s) for s in (folder / "cases.jsonl").read_text().splitlines()
        ]
        assert [project(r) for r in rows] == [baseline, candidates[i]] * 2
        summary = json.loads((folder / "summary.json").read_text())
        assert summary["exit_code"] == [1, 0, 2][i]
    recovery = json.loads((M3 / "recovery/summary.json").read_text())
    assert [p["change"] for p in recovery["pairs"]] == ["recovery", "recovery"]


def test_score_table():
    page = Page()
    page.feed((ROOT / "index.html").read_text(encoding="utf8"))
    metrics = json.loads((STUDY / "metrics.json").read_text())["overall"]
    expected = []
    for name, method in [
        ("Reply only", "reply_only"),
        ("Stored state", "state"),
        ("State + events", "rules"),
    ]:
        m = metrics[method]
        faults = m["tp"] + m["fn"] + m["fault_abstentions"]
        undecided = m["fault_abstentions"] + m["clean_abstentions"]
        expected.extend(
            [
                name,
                f"{m['tp']}/{faults}",
                f"{m['fp']}/{m['n'] - faults}",
                f"{undecided}/{m['n']}",
            ]
        )
    assert page.cells == expected
