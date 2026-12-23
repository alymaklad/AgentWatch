"""Install only the two locked Node dependencies needed for Khatwa study probes."""

import json
import shutil
import subprocess
from pathlib import Path

from agentwatch.runner.workflows import PINS, verified


def setup():
    root = Path(".agentwatch/khatwa")
    if not verified(root, PINS["khatwa"]):
        raise SystemExit(
            "Run scripts/setup_workflows.py with a clean Khatwa checkout first"
        )
    if not (root / "tests/pg.ts").exists():
        subprocess.run(
            ["git", "-C", str(root), "sparse-checkout", "add", "src/server", "tests"],
            check=True,
        )
    packages = json.loads((root / "package-lock.json").read_text(encoding="utf8"))[
        "packages"
    ]
    names = ["luxon", "@electric-sql/pglite"]
    deps = {n: packages["node_modules/" + n]["version"] for n in names}
    package = {"name": "agentwatch-khatwa-study", "private": True, "dependencies": deps}
    pinned = {"": package}
    for name in names:
        key = "node_modules/" + name
        pinned[key] = {
            k: packages[key][k] for k in ("version", "resolved", "integrity")
        }
    folder = Path(".agentwatch/khatwa-runtime")
    folder.mkdir(exist_ok=True)
    for filename, content in [
        ("package.json", package),
        ("package-lock.json", {"lockfileVersion": 3, "packages": pinned}),
    ]:
        (folder / filename).write_text(json.dumps(content, indent=2), encoding="utf8")
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("npm required")
    subprocess.run(
        [npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"],
        cwd=folder,
        check=True,
    )
    print(deps)


if __name__ == "__main__":
    setup()
