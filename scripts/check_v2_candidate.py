"""Read-only replay of V2 candidate development results and collection verification."""

import csv
import json
from pathlib import Path

from evaluator_v2 import replay, validation

FOLDER = Path(".agentwatch/studies/v2-validation-01")
REPORT = Path("reports/m6/evaluator-v2")


def check():
    for folder in ("v2-pilot-02", "v2-comparison-01"):
        result, _ = replay.replay(FOLDER.parent / folder)
        if result != replay.read(REPORT / f"candidate-{result['split']}.json"):
            raise ValueError("candidate replay changed")
    receipt = validation.verify(FOLDER)
    saved = replay.read(REPORT / "candidate-receipt.json")
    if (
        receipt != saved["collection"]
        or replay.read(FOLDER / "started.json") != saved["start"]
    ):
        raise ValueError("changed collection receipt")
    lock = replay.read(validation.LOCK)
    if saved["start"]["at"] <= lock["at"]:
        raise ValueError("collection predates freeze")
    with (FOLDER / "review-by-run.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (
        len(rows) != lock["attempts"]
        or len({r["id"] for r in rows}) != len(rows)
        or any(r["label"] or r["reason"] for r in rows)
    ):
        raise ValueError("expected blank unique review rows")
    print(
        json.dumps(
            {
                "attempts": len(rows),
                "statuses": receipt["statuses"],
                "adapters": receipt["adapters"],
            }
        )
    )


if __name__ == "__main__":
    check()
