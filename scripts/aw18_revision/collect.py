"""Run the two local probes without inheriting credentials."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from agentwatch.runner.workflows import PINS, verified
from agentwatch.study import khatwa, propflow

HERE = Path(__file__).resolve().parent


def collect():
    if not (
        verified(propflow.ROOT, propflow.PIN)
        and verified(khatwa.ROOT, PINS["khatwa"])
        and khatwa.runtime_ready()
    ):
        raise ValueError("check pinned applications and local runtime")

    def run(*cmd):
        with TemporaryDirectory() as cwd:
            result = subprocess.run(
                cmd,
                check=False,
                cwd=cwd,
                env={
                    k: os.environ[k]
                    for k in (
                        "PATH",
                        "SYSTEMROOT",
                        "TEMP",
                        "TMP",
                        "WINDIR",
                        "SYSTEMDRIVE",
                    )
                    if k in os.environ
                },
                capture_output=True,
                encoding="utf8",
                timeout=45,
            )
            if result.returncode:
                raise RuntimeError(result.stderr[-1200:])
            return json.loads(result.stdout)

    return {
        "inbox": run(sys.executable, "-I", "-B", HERE / "inbox.py", propflow.ROOT),
        "week": run(
            "node",
            "--experimental-strip-types",
            HERE / "week.mjs",
            khatwa.ROOT,
            khatwa.RUNTIME,
        ),
    }
