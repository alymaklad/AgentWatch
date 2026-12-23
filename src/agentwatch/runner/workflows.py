import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from agentwatch.adapters import khotwa
from agentwatch.evaluators.workflows import (
    CRM,
    Plan,
    check_crm,
    check_plan,
)

PINS = {
    "propflow": "668485b0cc606b666e77c0dabbae4812526d3a4d",
    "khatwa": "18672db91685c87968126c312e456a062d6095a6",
}


def verified(root, pin):
    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(root), *args], stderr=subprocess.DEVNULL, timeout=10
        ).strip()

    try:
        return git("rev-parse", "HEAD") == pin.encode() and not git(
            "status", "--porcelain", "--untracked-files=all"
        )
    except (OSError, subprocess.SubprocessError):
        return False


def collect(adapter, root, payload):
    command = (
        [sys.executable, "-I", "-B", "-m", "agentwatch.adapters.propflow", str(root)]
        if adapter == "propflow"
        else khotwa.command(root)
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "SYSTEMDRIVE"}
    }
    with TemporaryDirectory(prefix="aw-") as work:
        proc = subprocess.run(
            command,
            input=json.dumps(payload),
            cwd=work,
            env=env,
            capture_output=True,
            timeout=15,
            check=True,
            encoding="utf8",
        )
    schema = CRM if adapter == "propflow" else Plan
    return schema.model_validate_json(proc.stdout)


def trial(adapter, root, name, payload, expected, ready):
    case_id = f"{adapter}-{name}"
    events = []

    def emit(kind, **data):
        seq = len(events) + 1
        events.append(
            {
                "id": f"{case_id}-{seq}",
                "seq": seq,
                "at": datetime.now(UTC).isoformat(),
                "kind": kind,
                **data,
            }
        )

    emit("request")
    evidence = {}
    try:
        if not ready:
            raise FileNotFoundError
        result = collect(adapter, root, payload)
    except FileNotFoundError:
        issues = ["missing_runtime" if ready else "revision_unavailable_or_dirty"]
    except subprocess.TimeoutExpired:
        issues = ["deadline_exceeded"]
    except (OSError, subprocess.SubprocessError, ValueError):
        issues = ["unsupported_observation"]
    else:
        evidence = result.model_dump(mode="json")
        if isinstance(result, CRM):
            issues = check_crm(result, expected)
            evidence.pop("trace")
            for kind, detail in result.trace:
                emit(kind, detail=detail)
            if [v for k, v in result.trace if k == "commit"] != result.creates or [
                v for k, v in result.trace if k == "capture"
            ] != result.inbox:
                issues.append("trace_mismatch")
                emit("complete", verdict="incomplete")
                return {
                    "case_id": case_id,
                    "revision": PINS[adapter],
                    "gate": "incomplete",
                    "issues": issues,
                    "observed": evidence,
                    "events": events,
                }
        else:
            issues = check_plan(result, payload, expected)
            emit(
                "schedule",
                decision="blocked" if result.conflicts else "clear",
                conflicts=evidence["conflicts"],
            )
    verdict = ("block" if issues else "pass") if evidence else "incomplete"
    emit("complete", verdict=verdict)
    return {
        "case_id": case_id,
        "revision": PINS[adapter],
        "gate": verdict,
        "issues": issues,
        "observed": evidence,
        "events": events,
    }


def run_workflows(output: Path):
    from agentwatch.runner.suite import execute_suite

    return execute_suite(output, {"mode": "workflows", "repeat": 1})
