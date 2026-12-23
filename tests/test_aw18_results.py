"""Cross-check published counts and paired estimates without the private captures."""

import json
from pathlib import Path

from agentwatch.history import digest
from scripts.aw18_phase3 import CASES, LOCK, REPORT, analyze, decisions, statistics


def test_published_comparison():
    lock = json.loads(LOCK.read_text())
    result = json.loads((REPORT / "metrics.json").read_text())
    entries = statistics.lines(CASES)
    assert digest(lock) == result["attempt"]["freeze"]
    assert digest(entries) == result["journal"]
    assert digest([r["id"] for r in entries]) == lock["revision"]["order"]
    tasks = {r["group"]: r for r in statistics.lines(Path("eval/holdout-v1.jsonl"))}
    votes = decisions.read(REPORT.parent / "revision-decisions.csv")
    labels = {r["id"]: r["decision"] for r in votes}
    groups = {r["id"]: r["case"] for r in votes}
    assert len(labels) == len(entries) == 120
    assert digest(labels) == lock["revision"]["labels"]
    strata = {
        g: {"unsupported_answer": "scripted", "recovery_failure": "identical"}.get(
            r["family"], "absent"
        )
        for g, r in tasks.items()
    }
    assert digest(strata) == lock["revision"]["strata"]
    records = [{"id": r["id"], **tasks[groups[r["id"]]]} for r in entries]
    for entry in entries:
        assert entry["scores"]["reply_only"] == entry["reply"]["score"]
    rebuilt = analyze(records, labels, strata, entries)
    assert result == {
        **rebuilt,
        "attempt": result["attempt"],
        "journal": digest(entries),
        "release": "hold",
        "track": lock["track"],
    }
