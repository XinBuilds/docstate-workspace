"""Command line interface for docstate-workspace."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import print_report, run_check
from .contract import audit
from .fix import fix_project, print_fix
from .init import init_project
from .walktest import print_walktest, walktest


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dsw",
        description="Keep a project workspace self-describing: current step, next action, last check.",
    )
    parser.add_argument("--version", action="version", version=f"dsw {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="create a control page, stage contract, and first check")
    init.add_argument("path")
    init.add_argument("--name")
    init.add_argument("--stage", default="idea")
    init.add_argument("--lang", choices=("en", "zh"), default="en")
    init.add_argument("--force", action="store_true")

    audit_cmd = sub.add_parser("audit", help="report gaps against the workspace contract")
    audit_cmd.add_argument("path", nargs="?", default=".")
    audit_cmd.add_argument("--json", action="store_true")
    audit_cmd.add_argument("--fix", action="store_true", help="apply mechanical fixes")
    audit_cmd.add_argument("--dry-run", action="store_true", help="show the diff without writing (requires --fix)")

    check = sub.add_parser("check", help="write checks/latest.md with a verdict")
    check.add_argument("path", nargs="?", default=".")
    check.add_argument("--json", action="store_true")

    walk = sub.add_parser("walktest", help="answer the three questions and write checks/walktest.md")
    walk.add_argument("path", nargs="?", default=".")
    walk.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command == "init":
        try:
            report, out = init_project(
                Path(args.path),
                name=args.name,
                stage=args.stage,
                lang=args.lang,
                force=args.force,
            )
        except (FileExistsError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"created: {Path(args.path).resolve()}")
        print(f"wrote: {out}")
        print(f"audit: {'PASS' if report.ok else 'FAIL'}")
        if not report.ok:
            for gap in report.gaps:
                if gap.severity == "error":
                    print(f"  ! [{gap.code}] {gap.message}")
        return 0 if report.ok else 1

    if args.command == "audit":
        if args.dry_run and not args.fix:
            print("error: --dry-run requires --fix", file=sys.stderr)
            return 2
        if args.fix:
            result = fix_project(Path(args.path), dry_run=args.dry_run)
            if args.json:
                print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            else:
                print_fix(result)
            return result.code
        report = audit(Path(args.path))
        if args.json:
            print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        else:
            print_report(report)
        return 0 if report.ok else 1

    if args.command == "check":
        report, out = run_check(Path(args.path))
        if args.json:
            payload = report.to_dict()
            payload["written"] = str(out)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(f"wrote: {out}")
            print_report(report)
        return 0 if report.ok else 1

    if args.command == "walktest":
        report, out, ok = walktest(Path(args.path))
        if args.json:
            payload = report.to_dict()
            payload["written"] = str(out)
            payload["walktest_ok"] = ok
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print_walktest(report, out, ok)
        return 0 if ok else 1

    return 2
