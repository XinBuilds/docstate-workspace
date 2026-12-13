"""Audit a project against the workspace contract."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .contract import Gap, Report, audit, find_check_link, find_control, now_iso


def print_report(report: Report) -> None:
    print(f"=== dsw audit: {report.root} ===")
    print(f"control: {report.control_page or '(none)'}")
    print(f"Q1 where: {report.where or '(missing)'}")
    print(f"Q2 next: {report.next_action or '(missing)'}")
    if report.workspace_check or report.domain_check:
        for label, check in (("workspace", report.workspace_check), ("domain", report.domain_check)):
            if check:
                print(
                    f"Q3 {label}: {check.verdict} | {check.timestamp or '(no timestamp)'} | {check.command or '(no command)'}"
                )
            else:
                print(f"Q3 {label}: (none)")
    else:
        print("Q3 last check: (missing)")
    if report.gaps:
        print("\ngaps:")
        for gap in report.gaps:
            mark = "!" if gap.severity == "error" else "~"
            print(f"  {mark} [{gap.code}] {gap.message}")
    print("\nresult:", "PASS" if report.ok else "FAIL")


def run_check(root: Path) -> tuple[Report, Path]:
    """Write checks/latest.md and return the final audit."""
    root = root.resolve()
    structural = audit(root, include_check=False)
    control = find_control(root)
    if control and not find_check_link(control.read_text(encoding="utf-8")):
        structural.gaps.append(
            Gap(
                "NO_CHECK_LINK",
                "Control page does not link to a check result (e.g. checks/latest.md).",
                question="last",
            )
        )

    checks = root / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    out = checks / "workspace.md"

    errors = [gap for gap in structural.gaps if gap.severity == "error"]
    if errors:
        verdict = f"fail: {len(errors)} gap(s) ({errors[0].code})"
    else:
        verdict = "pass"

    lines = [
        "---",
        'title: "Latest check"',
        f"created: {date.today().isoformat()}",
        "---",
        verdict,
        f"{now_iso()} · dsw check .",
        "",
        "## Failures",
        "",
    ]
    if errors:
        lines.extend(f"- [{gap.code}] {gap.message}" for gap in errors)
    else:
        lines.append("- none")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return audit(root, include_check=True), out
