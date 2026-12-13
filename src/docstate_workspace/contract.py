"""Workspace contract parsing and audit.

Two check artifacts are distinguished:

- workspace check: ``checks/workspace.md``, written by ``dsw check``; it proves
  the workspace is structurally readable.
- domain check: any project-owned check (for example ``checks/latest.md`` or
  ``content/briefs/<id>/check.md``); it proves the project's own work.

A workspace check alone is not domain evidence. The audit reports both and
warns when one is missing.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess

CONTROL_NAMES = ("WORKSPACE.md", "README.md", "CONTEXT.md")
VERDICT = re.compile(r"^(pass|fail\b.*)$", re.IGNORECASE)
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})?)?")
TABLE_SEPARATOR = re.compile(r"^\|?[\s:-]+\|")


@dataclass
class Gap:
    code: str
    message: str
    severity: str = "error"
    question: str = ""


@dataclass
class CheckResult:
    path: str
    verdict: str
    timestamp: str
    command: str
    failures: list[str] = field(default_factory=list)
    kind: str = ""
    head: str = ""
    cwd: str = ""
    dirty: str = ""
    duration_ms: str = ""
    output_sha256: str = ""


@dataclass
class Report:
    root: str
    control_page: str | None = None
    where: str | None = None
    next_action: str | None = None
    workspace_check: CheckResult | None = None
    domain_check: CheckResult | None = None
    gaps: list[Gap] = field(default_factory=list)

    @property
    def last_check(self) -> CheckResult | None:
        return self.workspace_check or self.domain_check

    @property
    def ok(self) -> bool:
        return not any(gap.severity == "error" for gap in self.gaps)

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "control_page": self.control_page,
            "answers": {
                "where": self.where,
                "next": self.next_action,
                "last_check": asdict(self.last_check) if self.last_check else None,
                "workspace_check": asdict(self.workspace_check) if self.workspace_check else None,
                "domain_check": asdict(self.domain_check) if self.domain_check else None,
            },
            "gaps": [asdict(gap) for gap in self.gaps],
            "ok": self.ok,
        }


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2].lstrip("\n")
    return text


def frontmatter_value(text: str, key: str) -> str | None:
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    match = re.search(rf"^{re.escape(key)}\s*:\s*(.+)$", parts[1], re.MULTILINE)
    if not match:
        return None
    return match.group(1).strip().strip('"').strip("'")


def section(text: str, *names: str) -> str:
    """Return the body of the first heading containing one of *names*."""
    out: list[str] = []
    inside = False
    level = 0
    for line in text.splitlines():
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            if inside and len(heading.group(1)) <= level:
                break
            if not inside and any(name.lower() in heading.group(2).lower() for name in names):
                inside = True
                level = len(heading.group(1))
                continue
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def first_value(block: str) -> str | None:
    lines = [line.strip() for line in block.splitlines()]
    for index, line in enumerate(lines):
        if not line or line.startswith("<!--") or line.startswith(">"):
            continue
        if TABLE_SEPARATOR.match(line):
            continue
        if line.startswith("|"):
            following = index + 1
            while following < len(lines) and not lines[following]:
                following += 1
            if following < len(lines) and TABLE_SEPARATOR.match(lines[following]):
                continue
        value = re.sub(r"^[-*]\s+", "", line)
        value = re.sub(r"^\*\*(.+?)\*\*[：:]\s*", r"\1: ", value)
        return value
    return None


def find_control(root: Path) -> Path | None:
    for name in CONTROL_NAMES:
        path = root / name
        if path.is_file():
            return path
    return None


def find_check_links(text: str) -> list[str]:
    """Return unique check links in document order."""
    out: list[str] = []
    for match in LINK.finditer(text):
        target = match.group(1).strip()
        normalized = target.replace("\\", "/")
        base = normalized.rsplit("/", 1)[-1].lower()
        if not normalized.endswith(".md") or "checklist" in normalized.lower() or base == "walktest.md":
            continue
        if base == "check.md" or base.startswith("check-") or "/checks/" in normalized:
            if target not in out:
                out.append(target)
    for match in re.finditer(r"(?<![\w/])((?:[\w.-]+/)*checks?/[\w.-]+\.md)", text):
        target = match.group(1)
        if target not in out and not target.lower().endswith("walktest.md"):
            out.append(target)
    return out


def find_check_link(text: str) -> str | None:
    links = find_check_links(text)
    return links[0] if links else None


def classify_check(path: Path) -> str:
    path = path.resolve()
    if path.parent.name == "checks" and path.name == "workspace.md":
        return "workspace"
    return "domain"


def parse_check(path: Path) -> CheckResult | None:
    if not path.is_file():
        return None
    body = strip_frontmatter(path.read_text(encoding="utf-8"))
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if not lines:
        return CheckResult(str(path), "", "", "")
    verdict = lines[0]
    timestamp = ""
    command = ""
    if len(lines) > 1:
        second = lines[1]
        if " · " in second:
            left, right = second.split(" · ", 1)
            timestamp = left.strip()
            command = right.strip()
        else:
            match = TIMESTAMP.search(second)
            if match:
                timestamp = match.group(0)
                command = second[match.end():].strip(" ·-")
            else:
                command = second
    failures: list[str] = []
    fail_block = section(body, "不符项", "Failures", "Failure")
    for line in fail_block.splitlines():
        item = line.strip().lstrip("-*").strip()
        if item and item.lower() not in {"无", "none", "no failures"}:
            failures.append(item)
    meta: dict[str, str] = {}
    for line in body.splitlines():
        match = re.match(r"^(head|cwd|dirty|duration_ms|output_sha256):\s*(.*)$", line.strip())
        if match:
            meta[match.group(1)] = match.group(2).strip()
    return CheckResult(
        str(path), verdict, timestamp, command, failures,
        head=meta.get("head", ""),
        cwd=meta.get("cwd", ""),
        dirty=meta.get("dirty", ""),
        duration_ms=meta.get("duration_ms", ""),
        output_sha256=meta.get("output_sha256", ""),
    )


def _git_output(cwd: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _check_cwd(root: Path, result: CheckResult) -> Path:
    if not result.cwd:
        return root
    candidate = Path(result.cwd)
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


def _timestamp_epoch(value: str) -> float | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def audit(root: Path, *, include_check: bool = True) -> Report:
    root = root.resolve()
    report = Report(root=str(root))
    control = find_control(root)
    if control is None:
        report.gaps.append(
            Gap("NO_CONTROL", "No control page (README.md or CONTEXT.md) at project root.", question="where")
        )
        return report
    report.control_page = control.name
    text = control.read_text(encoding="utf-8")

    where = frontmatter_value(text, "current_step") or first_value(
        section(text, "当前步骤", "当前阶段", "当前状态", "现在是什么状态", "Current step", "Current phase", "Current status")
    )
    if where:
        report.where = where
        if where.startswith("|"):
            report.gaps.append(
                Gap(
                    "CURRENT_STEP_TABLE",
                    "Current step came from a table row; add a one-line step for a memoryless read.",
                    severity="warning",
                    question="where",
                )
            )
        if len(where) > 300:
            report.gaps.append(
                Gap(
                    "CURRENT_STEP_LONG",
                    "Current step looks like a status paragraph; name the step and link to details.",
                    severity="warning",
                    question="where",
                )
            )
    else:
        report.gaps.append(
            Gap("NO_CURRENT_STEP", "Control page has no 'Current step' / '当前步骤' section with a value.", question="where")
        )

    next_action = frontmatter_value(text, "next_action") or first_value(
        section(text, "下一步", "下一验证动作", "下一步行动", "下一项", "Next action", "Next step", "What is next", "What's next")
    )
    if next_action:
        report.next_action = next_action
        if len(next_action) > 240 or next_action.count("；") >= 3:
            report.gaps.append(
                Gap(
                    "NEXT_ACTION_LONG",
                    "Next action looks like a status paragraph; keep one action on the control page.",
                    severity="warning",
                    question="next",
                )
            )
    else:
        report.gaps.append(
            Gap("NO_NEXT_ACTION", "Control page has no 'Next action' / '下一步' section with a value.", question="next")
        )

    if not include_check:
        return report

    links = find_check_links(text)
    if not links:
        report.gaps.append(
            Gap("NO_CHECK_LINK", "Control page does not link to a check result (e.g. checks/workspace.md).", question="last")
        )
        return report

    for link in links:
        target = (control.parent / link).resolve()
        if not target.is_file():
            report.gaps.append(Gap("CHECK_MISSING", f"Linked check result does not exist: {link}", question="last"))
            continue
        result = parse_check(target)
        if not result or not VERDICT.match(result.verdict or ""):
            report.gaps.append(
                Gap("CHECK_VERDICT", f"Check result has no valid verdict (pass / fail: reason): {link}", question="last")
            )
            continue
        result.kind = classify_check(target)
        if result.verdict.lower().startswith("fail"):
            report.gaps.append(Gap("CHECK_FAILED", f"Check failed: {link}: {result.verdict}", question="last"))
        if not TIMESTAMP.search(result.timestamp or ""):
            report.gaps.append(Gap("CHECK_TIMESTAMP", f"Check result has no timestamp: {link}", question="last"))
        if not result.command:
            report.gaps.append(Gap("CHECK_COMMAND", f"Check result has no command: {link}", question="last"))
        if result.kind == "workspace":
            if report.workspace_check is None:
                report.workspace_check = result
            else:
                report.gaps.append(
                    Gap("MULTIPLE_WORKSPACE_CHECKS", f"More than one workspace check link: {link}", severity="warning")
                )
        else:
            if report.domain_check is None:
                report.domain_check = result
            else:
                report.gaps.append(
                    Gap("MULTIPLE_DOMAIN_CHECKS", f"More than one domain check link: {link}", severity="warning")
                )

    if report.workspace_check is None:
        report.gaps.append(
            Gap(
                "NO_WORKSPACE_CHECK",
                "No workspace check; run `dsw check .` and link checks/workspace.md.",
                severity="warning",
            )
        )
    if report.domain_check is None:
        report.gaps.append(
            Gap(
                "NO_DOMAIN_CHECK",
                "No domain check; the workspace check only proves structure.",
                severity="warning",
            )
        )
    context = root / "CONTEXT.md"
    if report.domain_check is not None and context.is_file():
        checked_at = _timestamp_epoch(report.domain_check.timestamp)
        if checked_at is not None and checked_at + 1 < context.stat().st_mtime:
            report.gaps.append(
                Gap(
                    "CHECK_STALE",
                    "Domain check predates CONTEXT.md; rerun the domain check.",
                    severity="warning",
                    question="last",
                )
            )
    if report.domain_check is not None:
        check_cwd = _check_cwd(root, report.domain_check)
        current_head = _git_output(check_cwd, "rev-parse", "HEAD")
        if report.domain_check.head and current_head and report.domain_check.head != current_head:
            report.gaps.append(
                Gap(
                    "CHECK_HEAD_STALE",
                    f"Domain check was recorded at HEAD {report.domain_check.head[:12]}, current is {current_head[:12]}.",
                    severity="warning",
                    question="last",
                )
            )
        elif not report.domain_check.head:
            report.gaps.append(
                Gap(
                    "CHECK_NO_PROVENANCE",
                    "Domain check has no head/cwd metadata; record it with `dsw record` for provenance.",
                    severity="warning",
                    question="last",
                )
            )
        if report.domain_check.dirty == "true":
            report.gaps.append(
                Gap(
                    "CHECK_DIRTY",
                    "Domain check was recorded on a dirty worktree; rerun on a clean tree before release.",
                    severity="warning",
                    question="last",
                )
            )

    if not (root / "CONTEXT.md").is_file():
        report.gaps.append(
            Gap(
                "NO_STAGE_CONTRACT",
                "No CONTEXT.md; fine for one-off work, required for stages that have run twice.",
                severity="warning",
            )
        )
    return report


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
