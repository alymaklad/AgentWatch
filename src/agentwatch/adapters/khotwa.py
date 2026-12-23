"""Khotwa is published as Khatwa. Use a fixed local ISO week, Monday 2026-01-05."""

from pathlib import Path


def command(root: Path):
    return [
        "node",
        "--experimental-strip-types",
        str(Path(__file__).with_name("khatwa.mjs")),
        str(root),
    ]


def session(name, time, minutes=30, days=(1,)):
    return {
        "name": name,
        "scheduledTime": time,
        "targetMinutes": minutes,
        "days": list(days),
    }


def fixtures():
    locked = [{"name": "locked", "days": [1], "start": 540, "end": 600}]
    for name, sessions, budget, required, conflicts in [
        ("adjacent", [session("a", "10:00")], 60, [30], []),
        ("occupied", [session("a", "09:45")], 60, [30], [["a", "locked", 1]]),
        (
            "internal",
            [session("a", "10:00"), session("b", "10:15")],
            60,
            [30, 30],
            [["a", "b", 1]],
        ),
        ("other-day", [session("a", "09:00", days=(2,))], 60, [30], []),
        ("budget", [session("a", "11:00", 60, (1, 3))], 60, [30], []),
        (
            "two-tasks",
            [session("a", "08:30"), session("b", "10:00", 45)],
            75,
            [30, 45],
            [],
        ),
    ]:
        yield (
            name,
            {"occupied": locked, "sessions": sessions, "budget": budget},
            (required, conflicts),
        )
