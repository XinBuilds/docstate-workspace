"""Mechanical fixes for workspace-contract gaps.

Only these actions are allowed:

- create ``checks/workspace.md`` when no project-owned check exists;
- add a link to the latest check artifact on the control page.

Prose decisions (the current step, the single next action, what history to move)
stay with the owner. ``--dry-run`` shows the diff and writes nothing.
"""

from __future__ import annotations

import difflib
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from .contract import Report, VERDICT, audit, find_check_link, find_control, now_iso, parse_check

SKIP_DIRS = {".git", "node_modules", "archive", "dist", "build", "__pycache__"}


@dataclass
class FixAction:
    kind: str
    path: str
    detail: str
    diff: str = ""


@dataclass
class FixResult:
    root: str
    dry_run: bool
    actions: list[FixAction] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    report: Report | None = None
    code: int = 0
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "dry_run": self.dry_run,
            "actions": [asdict(action) for action in self.actions],
            "changed": self.changed,
            "code": self.code,
            "message": self.message,
            "report": self.report.to_dict() if self.report else None,
        }


def _is_zh(text: str) -> bool:
    return any(key in text for key in ("当前步骤", "当前阶段", "当前状态", "最近一次检查"))


def _diff(rel: str, old: str, new: str) -> str:
    fromfile = "/dev/null" if not old else f"a/{rel}"
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=fromfile,
            tofile=f"b/{rel}",
        )
    )


def _link_line(rel: str, verdict: str, timestamp: str, zh: bool, *, label: str = "") -> str:
    detail = " ".join(part for part in (timestamp, verdict) if part)
    prefix = f"{label}：" if zh and label else f"{label}: " if label else ""
    body = f"[{rel}]({rel})"
    if detail:
        body += f"（{detail}）" if zh else f" ({detail})"
    return f"- {prefix}{body}"


def _insert_link(text: str, line: str, section_line: str, heading: str) -> str:
    if find_check_link(text):
        return text
    lines = text.splitlines()

    for index, current in enumerate(lines):
        if re.match(r"^##\s+.*(最近一次检查|工作区检查|Latest check|Workspace check)", current):
            merged = lines[: index + 1] + ["", line] + lines[index + 1 :]
            return "\n".join(merged).rstrip() + "\n"

    current_heading = re.compile(
        r"^##\s+.*(当前步骤|当前阶段|当前状态|现在是什么状态|Current step|Current phase|Current status)"
    )
    start = next((index for index, current in enumerate(lines) if current_heading.match(current)), None)
    if start is not None:
        end = next((index for index in range(start + 1, len(lines)) if lines[index].startswith("## ")), len(lines))
        block = [heading, "", section_line]
        if end == 0 or lines[end - 1].strip():
            block = [""] + block
        if end < len(lines) and lines[end].strip():
            block = block + [""]
        merged = lines[:end] + block + lines[end:]
        return "\n".join(merged).rstrip() + "\n"

    merged = lines + ["", heading, "", section_line]
    return "\n".join(merged).rstrip() + "\n"


def _workspace_check_text(report: Report) -> tuple[str, str, str]:
    errors = [gap for gap in report.gaps if gap.severity == "error"]
    verdict = "pass" if not errors else f"fail: {len(errors)} gap(s) ({errors[0].code})"
    timestamp = now_iso()
    lines = [
        "---",
        'title: "Workspace check"',
        f"created: {date.today().isoformat()}",
        "---",
        verdict,
        f"{timestamp} · dsw check .",
        "",
        "## Failures",
        "",
    ]
    if errors:
        lines.extend(f"- [{gap.code}] {gap.message}" for gap in errors)
    else:
        lines.append("- none")
    return verdict, timestamp, "\n".join(lines) + "\n"


def discover_check_artifacts(root: Path) -> list[Path]:
    """Find project-owned check artifacts, newest first within each class."""
    root = root.resolve()
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".md"):
                continue
            lower = name.lower()
            if "checklist" in lower or lower == "walktest.md":
                continue
            path = Path(dirpath) / name
            if lower == "check.md" or lower.startswith("check-"):
                found.append(path)
            elif path.parent.name == "checks" and lower in {"latest.md", "workspace.md"}:
                found.append(path)

    def rank(path: Path) -> tuple[int, float]:
        rel = path.relative_to(root).as_posix()
        if rel == "checks/latest.md":
            return (0, -path.stat().st_mtime)
        if rel == "checks/workspace.md":
            return (1, -path.stat().st_mtime)
        if path.name == "check.md":
            return (2, -path.stat().st_mtime)
        return (3, -path.stat().st_mtime)

    return sorted(set(found), key=rank)


def _parseable(path: Path):
    parsed = parse_check(path)
    if parsed and VERDICT.match(parsed.verdict or ""):
        return parsed
    return None


def fix_project(root: Path, *, dry_run: bool = False) -> FixResult:
    root = Path(root).resolve()
    control = find_control(root)
    if control is None:
        return FixResult(
            root=str(root),
            dry_run=dry_run,
            report=audit(root),
            code=2,
            message="no control page (README.md or CONTEXT.md); cannot fix",
        )

    text = control.read_text(encoding="utf-8")
    zh = _is_zh(text)
    existing_link = find_check_link(text)
    if existing_link:
        target = (control.parent / existing_link).resolve()
        if target.is_file():
            report = audit(root)
            return FixResult(
                root=str(root),
                dry_run=dry_run,
                report=report,
                code=0 if report.ok else 1,
                message="check link already present; no mechanical changes",
            )
        return FixResult(
            root=str(root),
            dry_run=dry_run,
            report=audit(root),
            code=1,
            message=f"check link is broken: {existing_link}; not overwriting",
        )

    candidates = [path for path in discover_check_artifacts(root) if _parseable(path)]
    actions: list[FixAction] = []
    check_text: str | None = None

    if candidates:
        chosen = candidates[0]
        check_rel = os.path.relpath(chosen, control.parent).replace(os.sep, "/")
        parsed = _parseable(chosen)
        verdict = parsed.verdict if parsed else "unknown"
        timestamp = parsed.timestamp if parsed else ""
    else:
        structural = audit(root, include_check=False)
        verdict, timestamp, check_text = _workspace_check_text(structural)
        check_rel = "checks/workspace.md"

    if check_text is not None:
        heading = "## 工作区检查" if zh else "## Workspace check"
        label = "最近一次工作区检查" if zh else "Latest workspace check"
    else:
        heading = "## 最近一次检查" if zh else "## Latest check"
        label = "最近一次检查" if zh else "Last check"
    line = _link_line(check_rel, verdict, timestamp, zh, label=label)
    section_line = _link_line(check_rel, verdict, timestamp, zh)
    new_text = _insert_link(text, line, section_line, heading)

    if check_text is not None:
        actions.append(
            FixAction(
                kind="create_check",
                path=check_rel,
                detail=f"workspace check: {verdict}",
                diff=_diff(check_rel, "", check_text),
            )
        )
    actions.append(
        FixAction(
            kind="add_link",
            path=control.name,
            detail=f"link {check_rel}",
            diff=_diff(control.name, text, new_text),
        )
    )

    if dry_run:
        return FixResult(
            root=str(root),
            dry_run=True,
            actions=actions,
            report=audit(root),
            code=1 if actions else 0,
        )

    changed: list[str] = []
    if check_text is not None:
        target = root / check_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(check_text, encoding="utf-8")
        changed.append(check_rel)
    if new_text != text:
        control.write_text(new_text, encoding="utf-8")
        changed.append(control.name)

    final = audit(root)
    return FixResult(
        root=str(root),
        dry_run=False,
        actions=actions,
        changed=changed,
        report=final,
        code=0 if final.ok else 1,
    )


def print_fix(result: FixResult) -> None:
    print(f"=== dsw audit --fix: {result.root} ===")
    if result.message:
        print(result.message)
    if result.dry_run:
        print("dry-run: no files written")
    if not result.actions:
        print("plan: no mechanical fixes")
    else:
        print("plan:")
        for action in result.actions:
            print(f"  + {action.kind}: {action.detail}")
        if result.dry_run:
            for action in result.actions:
                if action.diff:
                    print(action.diff)
    if result.changed:
        print("changed: " + ", ".join(result.changed))
    if result.report:
        print(f"gaps: {len([gap for gap in result.report.gaps if gap.severity == 'error'])} error(s)")
        for gap in result.report.gaps:
            mark = "!" if gap.severity == "error" else "~"
            print(f"  {mark} [{gap.code}] {gap.message}")
    if result.dry_run:
        print("result:", "NO CHANGES" if result.code == 0 else "CHANGES PLANNED")
    else:
        print("result:", "PASS" if result.code == 0 else "FAIL")
