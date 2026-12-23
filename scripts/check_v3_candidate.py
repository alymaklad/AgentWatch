"""Check frozen V3, its development replay and the blank validation sheet."""

import argparse
import csv
import subprocess

from evaluator_v3 import validation as v

RECEIPT = v.LOCK.parent / "candidate-receipt.json"


def check(commit=None):
    if v.replay.run() != v.read(v.replay.REPORT):
        raise ValueError("candidate replay changed")
    receipt = v.verify(v.FOLDER)
    with (v.FOLDER / "review-by-run.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if (
        len(rows) != 48
        or len({r["id"] for r in rows}) != 48
        or any(r["label"] or r["reason"] for r in rows)
    ):
        raise ValueError("changed review sheet")
    if commit is None:
        commit = v.read(RECEIPT)["freeze_commit"]
    saved = subprocess.check_output(["git", "show", f"{commit}:{v.LOCK.as_posix()}"])
    if saved.decode().splitlines() != v.LOCK.read_text(encoding="utf8").splitlines():
        raise ValueError("lock differs from freeze commit")
    result = {
        "freeze_commit": commit,
        "collection": receipt,
        "start": v.read(v.FOLDER / "started.json"),
    }
    if not RECEIPT.exists():
        v.nat.write(RECEIPT, result)
    if v.read(RECEIPT) != result:
        raise ValueError("saved receipt differs")
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-commit")
    check(parser.parse_args().freeze_commit)
