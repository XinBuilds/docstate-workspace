"""Run the three-question walk test and write checks/walktest.md."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .contract import Report, audit, now_iso


def _answer(report: Report, question: str) -> tuple[str | None, list[str]]:
    gaps = [gap for gap in report.gaps if gap.question == question and gap.severity == "error"]
    if question == "where":
        return report.where, [gap.code for gap in gaps]
    if question == "next":
        return report.next_action, [gap.code for gap in gaps]
    if report.workspace_check is None and report.domain_check is None:
        return None, [gap.code for gap in gaps]

    def line(label: str, check) -> str:
        if check is None:
            return f"{label}: (none)"
        return f"{label}: {check.verdict} | {check.timestamp or '(no timestamp)'} | {check.command or '(no command)'}"

    answer = " | ".join(
        (
            line("workspace", report.workspace_check),
            line("domain", report.domain_check),
        )
    )
    return answer, [gap.code for gap in gaps]


def walktest(root: Path) -> tuple[Report, Path, bool]:
    root = root.resolve()
    report = audit(root)
    q1, q1_gaps = _answer(report, "where")
    q2, q2_gaps = _answer(report, "next")
    q3, q3_gaps = _answer(report, "last")
    ok = report.ok and q1 is not None and q2 is not None and q3 is not None

    checks = root / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    out = checks / "walktest.md"
    verdict = "pass" if ok else "fail: walk test did not answer all three questions"
    lines = [
        "---",
        'title: "Walk test"',
        f"created: {date.today().isoformat()}",
        "---",
        verdict,
        f"{now_iso()} · dsw walktest .",
        "",
        "## Q1 where",
        "",
        q1 or f"(missing: {', '.join(q1_gaps) or 'unknown'})",
        "",
        "## Q2 next",
        "",
        q2 or f"(missing: {', '.join(q2_gaps) or 'unknown'})",
        "",
        "## Q3 last check",
        "",
        q3 or f"(missing: {', '.join(q3_gaps) or 'unknown'})",
        "",
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report, out, ok


def print_walktest(report: Report, out: Path, ok: bool) -> None:
    q1, _ = _answer(report, "where")
    q2, _ = _answer(report, "next")
    q3, _ = _answer(report, "last")
    print(f"=== dsw walktest: {report.root} ===")
    print(f"Q1 where: {q1 or '(missing)'}")
    print(f"Q2 next: {q2 or '(missing)'}")
    print(f"Q3 last check: {q3 or '(missing)'}")
    print(f"wrote: {out}")
    print("result:", "PASS" if ok else "FAIL")
