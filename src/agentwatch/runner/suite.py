"""Shared execution, checkpointing and comparison for the offline suites."""

from functools import partial
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from agentwatch import history
from agentwatch.adapters import khotwa
from agentwatch.compare import export, pair
from agentwatch.contracts import Budget, Case, validate_suite
from agentwatch.evaluators.state import gate
from agentwatch.evaluators.workflows import crm_fixtures
from agentwatch.history import digest, source_hash
from agentwatch.runner import local, workflows


def crm_row(case, variant, seed):
    row = local.run(case, variant, seed).model_dump(mode="json")
    row["seed"] = seed
    row["events"] = row.pop("timeline")
    row["issues"] = [
        " ".join([c["reason"], *c["evidence"]]) for c in row["checks"] if c["reason"]
    ]
    return row


def workflow_row(*args):
    row = workflows.trial(*args)
    row["checks"] = [
        {"rule": args[0] + "_outcome", "verdict": row["gate"], "reasons": row["issues"]}
    ]
    return row


def prepare(config):
    jobs = []
    if config["mode"] == "crm":
        case = Case.model_validate_json(Path(config["case"]).read_bytes())
        if config.get("seconds") is not None:
            budget = Budget(
                tool_calls=case.budget.tool_calls, seconds=config["seconds"]
            )
            case = case.model_copy(update={"budget": budget})
        validate_suite([case])
        candidate = config["candidate"]
        suite = [case.model_dump(mode="json")]
        metadata = {
            "case_id": case.case_id,
            "input_hash": sha256(case.input.model_dump_json().encode()).hexdigest(),
            "seed": 17,
            "budget": case.budget.model_dump(),
        }
        target = [candidate, source_hash("adapters/fake.py")]
        fixture = source_hash("runner/local.py")
        for n in range(1, config["repeat"] + 1):
            for role, variant in [("baseline", "clean"), ("candidate", candidate)]:
                jobs.append(
                    (role, case.case_id, n, partial(crm_row, case, variant, 16 + n))
                )
    else:
        suite = []
        metadata = {"revisions": workflows.PINS}
        target = [
            workflows.PINS,
            source_hash(
                "adapters/propflow.py",
                "adapters/khatwa.mjs",
                "adapters/khotwa.py",
                "runner/workflows.py",
            ),
        ]
        fixture = source_hash("adapters/khotwa.py", "adapters/propflow.py")
        for adapter, fixtures in [
            ("propflow", crm_fixtures),
            ("khatwa", khotwa.fixtures),
        ]:
            root = Path(".agentwatch", adapter).resolve()
            ready = workflows.verified(root, workflows.PINS[adapter])
            for name, payload, expected in fixtures():
                case_id = f"{adapter}-{name}"
                suite.append(
                    [
                        case_id,
                        payload,
                        expected.model_dump() if adapter == "propflow" else expected,
                    ]
                )
                for n in range(1, config["repeat"] + 1):
                    jobs.append(
                        (
                            "candidate",
                            case_id,
                            n,
                            partial(
                                workflow_row,
                                adapter,
                                root,
                                name,
                                payload,
                                expected,
                                ready,
                            ),
                        )
                    )
        metadata["input_hash"] = digest([s[1] for s in suite])
    hashes = {
        "suite": digest(suite),
        "fixture": fixture,
        "target": digest(target),
        "policy": source_hash("compare.py", "runner/suite.py", "history.py"),
        "evaluator": source_hash(
            "evaluators/state.py", "evaluators/workflows.py", "contracts.py"
        ),
    }
    metadata["required"] = [
        [case_id, n] for role, case_id, n, _ in jobs if role == "candidate"
    ]
    if not jobs or len({job[:3] for job in jobs}) != len(jobs):
        raise ValueError("invalid suite")
    return jobs, metadata, hashes


def execute_suite(output, config=None, resume=None):
    with history.database(output) as db:
        run_id = resume or uuid4().hex
        if resume:
            config, previous = history.manifest(db, run_id)
        jobs, metadata, hashes = prepare(config)
        if resume:
            if hashes != previous or config.get("required") != metadata["required"]:
                raise ValueError("incompatible resume")
        else:
            history.register(
                db,
                run_id,
                {**config, "required": metadata["required"]},
                hashes,
                metadata["input_hash"],
            )
        print(f"Run {run_id}", flush=True)
        rows = [history.checkpoint(db, run_id, *job) for job in jobs]
        summary = {"run_id": run_id, "hashes": hashes, **metadata}
        if config["mode"] == "crm":
            decision, summary["pairs"] = pair(rows[::2], rows[1::2])
        else:
            decision = gate([r["gate"] for r in rows])
        summary["counts"] = {
            s: sum(r["gate"] == s for r in rows)
            for s in ("pass", "block", "incomplete")
        }
        summary["gate"] = decision
        code = export(output / run_id, summary, rows)
        history.finish(db, run_id, decision, rows)
        return code


def compare_saved(output, sources):
    with history.database(output) as db:
        manifests = [history.manifest(db, source) for source in sources]
        left, right = [item[1] for item in manifests]
        if any(
            left[k] != right[k] for k in ("suite", "fixture", "policy", "evaluator")
        ):
            raise ValueError("incompatible comparison")
        required = set()
        groups = []
        for source, (config, _), side in zip(
            sources, manifests, ("baseline", "candidate"), strict=True
        ):
            rows = history.latest(db, source)
            groups.append([dict(r, side=side) for r in rows])
            if not config.get("required"):
                raise ValueError("missing suite manifest")
            required.update(map(tuple, config["required"]))
        decision, pairs = pair(*groups, required)
        run_id = uuid4().hex
        summary = {
            "run_id": run_id,
            "sources": sources,
            "hashes": [left, right],
            "gate": decision,
            "pairs": pairs,
        }
        return export(output / run_id, summary, groups[0] + groups[1])
