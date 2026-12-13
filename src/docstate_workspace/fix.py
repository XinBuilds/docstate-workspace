"""Mechanical fixes for workspace-contract gaps.

Allowed actions:

- create ``checks/workspace.md`` when no workspace check exists;
- add a workspace-check link on the control page;
- add a domain-check link when a project-owned check exists but is not linked.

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

from .contract import (
    Report,
    VERDICT,
    audit,
    classify_check,
    find_check_links,
    find_control,
    now_iso,
    parse_check,
)

SKIP_DIRS = {".git", "node_modules", "archive", "dist", "build", "__pycache__"}
CURRENT_HEADING = re.compile(
    r"^##\s+.*(当前步骤|当前阶段|当前状态|现在是什么状态|Current step|Current phase|Current status)"
)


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
    control_diff: str = ""

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "dry_run": self.dry_run,
            "actions": [asdict(action) for action in self.actions],
            "changed": self.changed,
            "code": self.code,
            "message": self.message,
            "control_diff": self.control_diff,
            "report": self.report.to_dict() if self.report else None,
        }


def _is_zh(text: str) -> bool:
    return any(key in text for key in ("当前步骤", "当前阶段", "当前状态", "最近一次检查", "工作区检查"))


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


def _insert_link(text: str, line: str, section_line: str, heading: str, heading_pattern: str) -> str:
    lines = text.splitlines()

    for index, current in enumerate(lines):
        if re.match(rf"^##\s+.*({heading_pattern})", current):
            merged = lines[: index + 1] + ["", line] + lines[index + 1 :]
            return "\n".join(merged).rstrip() + "\n"

    start = next((index for index, current in enumerate(lines) if CURRENT_HEADING.match(current)), None)
    if start is not None:
        end = next((index for index in range(start + 1, len(lines)) if lines[index].startswith("## ")), len(lines))
        block = [heading, "", section_line]
        if end == 0 or lines[end - 1].strip():
            block = [""] + block
        if end < len(lines) and lines[end].strip():
            block = block + [""]
        merged = lines[:end] + block + lines[end:]
        return "\n".join(merged).rstrip() + "\n"

    return "\n".join(lines + ["", heading, "", section_line]).rstrip() + "\n"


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
    links = find_check_links(text)

    workspace_link: str | None = None
    domain_link: str | None = None
    for link in links:
        target = (control.parent / link).resolve()
        if classify_check(target) == "workspace":
            workspace_link = workspace_link or link
        else:
            domain_link = domain_link or link

    candidates = [path for path in discover_check_artifacts(root) if _parseable(path)]
    workspace_candidate = next((path for path in candidates if classify_check(path) == "workspace"), None)
    domain_candidates = [path for path in candidates if classify_check(path) == "domain"]

    actions: list[FixAction] = []
    messages: list[str] = []
    check_text: str | None = None
    new_text = text

    # Workspace check: create or link it.
    if workspace_link is None:
        if workspace_candidate is not None:
            parsed = _parseable(workspace_candidate)
            verdict = parsed.verdict if parsed else "unknown"
            timestamp = parsed.timestamp if parsed else ""
            rel = os.path.relpath(workspace_candidate, control.parent).replace(os.sep, "/")
        else:
            verdict, timestamp, check_text = _workspace_check_text(audit(root, include_check=False))
            rel = "checks/workspace.md"
            actions.append(
                FixAction(
                    kind="create_check",
                    path=rel,
                    detail=f"workspace check: {verdict}",
                    diff=_diff(rel, "", check_text),
                )
            )
        heading = "## 工作区检查" if zh else "## Workspace check"
        label = "最近一次工作区检查" if zh else "Latest workspace check"
        new_text = _insert_link(
            new_text,
            _link_line(rel, verdict, timestamp, zh, label=label),
            _link_line(rel, verdict, timestamp, zh),
            heading,
            r"工作区检查|Workspace check",
        )
        actions.append(FixAction(kind="add_workspace_link", path=control.name, detail=f"link {rel}"))
    else:
        target = (control.parent / workspace_link).resolve()
        if not target.is_file() and target == (root / "checks/workspace.md").resolve():
            verdict, timestamp, check_text = _workspace_check_text(audit(root, include_check=False))
            actions.append(
                FixAction(
                    kind="create_check",
                    path="checks/workspace.md",
                    detail=f"workspace check: {verdict}",
                    diff=_diff("checks/workspace.md", "", check_text),
                )
            )

    # Domain check: link an existing project-owned check; never invent one.
    if domain_link is None and domain_candidates:
        chosen = domain_candidates[0]
        parsed = _parseable(chosen)
        verdict = parsed.verdict if parsed else "unknown"
        timestamp = parsed.timestamp if parsed else ""
        rel = os.path.relpath(chosen, control.parent).replace(os.sep, "/")
        heading = "## 最近一次域检查" if zh else "## Latest domain check"
        label = "最近一次域检查" if zh else "Latest domain check"
        new_text = _insert_link(
            new_text,
            _link_line(rel, verdict, timestamp, zh, label=label),
            _link_line(rel, verdict, timestamp, zh),
            heading,
            r"最近一次域检查|Latest domain check|最近一次检查|Latest check",
        )
        actions.append(FixAction(kind="add_domain_link", path=control.name, detail=f"link {rel}"))
    elif domain_link is not None:
        target = (control.parent / domain_link).resolve()
        if not target.is_file():
            messages.append(f"domain check link is broken: {domain_link}; not overwriting")

    if not actions and not messages:
        messages.append("check links already present; no mechanical changes")

    control_diff = _diff(control.name, text, new_text) if new_text != text else ""

    if dry_run:
        return FixResult(
            root=str(root),
            dry_run=True,
            actions=actions,
            report=audit(root),
            code=1 if actions else 0,
            message="; ".join(messages),
            control_diff=control_diff,
        )

    changed: list[str] = []
    if check_text is not None:
        target = root / "checks/workspace.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(check_text, encoding="utf-8")
        changed.append("checks/workspace.md")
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
        message="; ".join(messages),
        control_diff=control_diff,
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
            if action.kind == "create_check" and action.diff:
                print(action.diff)
        if result.control_diff:
            print(result.control_diff)
    if result.changed:
        print("changed: " + ", ".join(result.changed))
    if result.report:
        errors = [gap for gap in result.report.gaps if gap.severity == "error"]
        print(f"gaps: {len(errors)} error(s)")
        for gap in result.report.gaps:
            mark = "!" if gap.severity == "error" else "~"
            print(f"  {mark} [{gap.code}] {gap.message}")
    if result.dry_run:
        print("result:", "NO CHANGES" if result.code == 0 else "CHANGES PLANNED")
    else:
        print("result:", "PASS" if result.code == 0 else "FAIL")
