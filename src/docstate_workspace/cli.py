"""Command line interface for docstate-workspace."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import print_report, run_check
from .context import check_context, render_suggestion, suggest_context, write_context
from .contract import audit
from .fix import fix_project, print_fix
from .init import init_project
from .record import record_check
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

    context = sub.add_parser("context", help="suggest or write a CONTEXT.md skeleton")
    context.add_argument("path", nargs="?", default=".")
    context.add_argument("--suggest", action="store_true")
    context.add_argument("--write", action="store_true")
    context.add_argument("--check", action="store_true", help="check backticked paths in CONTEXT.md")
    context.add_argument("--json", action="store_true")
    context.add_argument("--force", action="store_true")
    context.add_argument("--dry-run", action="store_true")
    context.add_argument("--lang", choices=("en", "zh"))
    context.add_argument("--external", action="append", help="external project root to check")
    context.add_argument("--strict", action="store_true", help="exit 1 when undocumented external scripts exist")

    record = sub.add_parser("record", help="run a check command and write checks/latest.md with provenance")
    record.add_argument("path", nargs="?", default=".")
    record.add_argument("--cmd", required=True, help="command to run (shell syntax)")
    record.add_argument("--cwd", help="working directory for the command (default: project root)")
    record.add_argument("--timeout", type=int, default=300)
    record.add_argument("--json", action="store_true")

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

    if args.command == "context":
        if args.check and (args.suggest or args.write):
            print("error: --check cannot be combined with --suggest or --write", file=sys.stderr)
            return 2
        if args.check:
            try:
                missing = check_context(
                    Path(args.path),
                    external_roots=[Path(path) for path in (args.external or [])],
                )
            except FileNotFoundError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 2
            if args.json:
                print(json.dumps(
                    {"ok": not missing, "missing": [token for token, _ in missing]},
                    ensure_ascii=False,
                    indent=2,
                ))
            elif missing:
                print(f"CONTEXT paths: {len(missing)} missing")
                for token, tried in missing:
                    print(f"  ! {token}")
                    for path in tried:
                        print(f"      tried {path}")
            else:
                print("CONTEXT paths: OK")
            return 1 if missing else 0
        if args.suggest == args.write:
            print("error: use exactly one of --suggest or --write", file=sys.stderr)
            return 2
        if args.dry_run and not args.write:
            print("error: --dry-run requires --write", file=sys.stderr)
            return 2
        if args.suggest:
            suggestion = suggest_context(
                Path(args.path),
                external_roots=[Path(path) for path in (args.external or [])],
            )
            if args.json:
                print(json.dumps(suggestion.to_dict(), ensure_ascii=False, indent=2))
            else:
                print(render_suggestion(suggestion))
            return 1 if args.strict and suggestion.undocumented_external_scripts else 0
        code, target, content = write_context(
            Path(args.path),
            force=args.force,
            dry_run=args.dry_run,
            lang=args.lang,
            external_roots=[Path(path) for path in (args.external or [])],
            strict=args.strict,
        )
        if args.json:
            print(
                json.dumps(
                    {"path": target, "code": code, "dry_run": args.dry_run, "content": content},
                    ensure_ascii=False,
                    indent=2,
                )
            )
        elif args.dry_run:
            print(content, end="")
        elif code == 0:
            print(f"wrote: {target}")
            print("next: fill each TODO, then run `dsw audit .` and `dsw walktest .`")
        else:
            print(f"error: {content}", file=sys.stderr)
        return code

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

    if args.command == "record":
        code, target, verdict = record_check(
            Path(args.path),
            args.cmd,
            cwd=Path(args.cwd) if args.cwd else None,
            timeout=args.timeout,
        )
        if args.json:
            print(json.dumps({"path": str(target), "code": code, "verdict": verdict}, ensure_ascii=False))
        else:
            print(f"wrote: {target}")
            print(f"verdict: {verdict}")
        return 0 if code == 0 else 1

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
