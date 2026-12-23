import argparse
import sqlite3
from pathlib import Path

from agentwatch.runner.local import VARIANTS
from agentwatch.runner.suite import compare_saved, execute_suite


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run, resume or compare offline evaluations."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--workflows", action="store_true", help="Run PropFlow and Khatwa"
    )
    mode.add_argument("--resume", metavar="RUN", help="Resume an existing evaluation")
    mode.add_argument(
        "--compare",
        nargs=2,
        metavar=("BASELINE", "CANDIDATE"),
        help="Compare saved candidate trials",
    )
    parser.add_argument(
        "--repeat", type=int, help="Number of fresh attempts per variant (1-100)"
    )
    parser.add_argument("--candidate", choices=VARIANTS)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".agentwatch"))
    parser.add_argument(
        "--seconds", type=float, help="Override both CRM wall time budgets"
    )
    args = parser.parse_args()
    if args.repeat is not None and not 1 <= args.repeat <= 100:
        parser.error("--repeat must be between 1 and 100")
    if (args.resume or args.compare or args.workflows) and (
        args.case or args.candidate or args.seconds is not None
    ):
        parser.error("CRM parameters only apply to new CRM runs")
    if (args.resume or args.compare) and args.repeat is not None:
        parser.error("Saved runs use their original repeat count")
    try:
        if args.compare:
            return compare_saved(args.output, args.compare)
        if args.resume:
            return execute_suite(args.output, resume=args.resume)
        config = {
            "mode": "workflows" if args.workflows else "crm",
            "repeat": args.repeat or 1,
        }
        if not args.workflows:
            config.update(
                case=str((args.case or Path("fixtures/crm/duplicate.json")).resolve()),
                candidate=args.candidate or "duplicate",
                seconds=args.seconds,
            )
        return execute_suite(args.output, config)
    except (ValueError, OSError, sqlite3.Error) as exc:
        safe = {
            "unknown run",
            "incompatible comparison",
            "incompatible resume",
            "missing observation",
            "missing checks",
            "duplicate trial key",
        }
        reason = str(exc) if str(exc) in safe else type(exc).__name__
        parser.exit(
            2,
            f"Incomplete ({reason}). Check run IDs, fingerprints, fixture and output directory.\n",
        )


if __name__ == "__main__":
    raise SystemExit(main())
