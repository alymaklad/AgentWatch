"""Fetch only the trusted source revisions used by the offline suite."""

import subprocess
from pathlib import Path

from agentwatch.runner.workflows import PINS, verified


def setup(base: Path):
    for name, repo, paths in [
        ("propflow", "PropFlow-AI", ["services/ai-qualification"]),
        ("khatwa", "Khatwa", ["src/server/ai"]),
    ]:
        root = base / name
        pin = PINS[name]
        if not root.exists():
            subprocess.run(
                [
                    "gh",
                    "repo",
                    "clone",
                    f"alymaklad/{repo}",
                    str(root),
                    "--",
                    "--filter=blob:none",
                    "--no-checkout",
                ],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(root), "sparse-checkout", "set", *paths], check=True
            )
            subprocess.run(
                ["git", "-C", str(root), "checkout", "--detach", pin], check=True
            )
        if not verified(root, pin):
            raise SystemExit(
                f"Cannot verify {root} at {pin}. Existing files left in place."
            )
        print(name, pin)


if __name__ == "__main__":
    setup(Path(".agentwatch"))
