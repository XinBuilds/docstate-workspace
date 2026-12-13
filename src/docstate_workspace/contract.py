"""Workspace contract parsing and audit.

The contract is deliberately small: a control page, a stage contract,
a latest check artifact, and a three-question walk test.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import re

CONTROL_NAMES = ("README.md", "CONTEXT.md")
VERDICT = re.compile(r"^(pass|fail\b.*)$", re.IGNORECASE)
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})?)?")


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


@dataclass
class Report:
    root: str
    control_page: str | None = None
    where: str | None = None
    next_action: str | None = None
    last_check: CheckResult | None = None
    gaps: list[Gap] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(g.severity == "error" for g in self.gaps)

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "control_page": self.control_page,
            "answers": {
                "where": self.where,
                "next": self.next_action,
                "last_check": asdict(self.last_check) if self.last_check else None,
            },
            "gaps": [asdict(g) for g in self.gaps],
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
    for line in block.splitlines():
        value = line.strip()
        if not value or value.startswith("<!--") or value.startswith(">"):
            continue
        value = re.sub(r"^[-*]\s+", "", value)
        value = re.sub(r"^\*\*(.+?)\*\*[：:]\s*", r"\1: ", value)
        return value
    return None


def find_control(root: Path) -> Path | None:
    for name in CONTROL_NAMES:
        path = root / name
        if path.is_file():
            return path
    return None


def find_check_link(text: str) -> str | None:
    for match in LINK.finditer(text):
        target = match.group(1).strip()
        normalized = target.replace("\\", "/")
        base = normalized.rsplit("/", 1)[-1].lower()
        if not normalized.endswith(".md") or "checklist" in normalized.lower():
            continue
        if base == "check.md" or base.startswith("check-") or "/checks/" in normalized:
            return target
    for match in re.finditer(r"(?<![\w/])((?:[\w.-]+/)*checks?/[\w.-]+\.md)", text):
        return match.group(1)
    return None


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
    return CheckResult(str(path), verdict, timestamp, command, failures)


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
        section(text, "当前步骤", "当前阶段", "当前状态", "现在是什么状态", "Current step", "Current phase", "Current status", "Where am I")
    )
    if where:
        report.where = where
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

    link = find_check_link(text)
    if not link:
        report.gaps.append(
            Gap("NO_CHECK_LINK", "Control page does not link to a check result (e.g. checks/latest.md).", question="last")
        )
        return report

    target = (control.parent / link).resolve()
    if not target.is_file():
        report.gaps.append(Gap("CHECK_MISSING", f"Linked check result does not exist: {link}", question="last"))
        return report

    result = parse_check(target)
    report.last_check = result
    if not result or not VERDICT.match(result.verdict or ""):
        report.gaps.append(
            Gap("CHECK_VERDICT", f"Check result has no valid verdict (pass / fail: reason): {link}", question="last")
        )
    elif result.verdict.lower().startswith("fail"):
        report.gaps.append(Gap("CHECK_FAILED", f"Last check failed: {result.verdict}", question="last"))
    if result and not TIMESTAMP.search(result.timestamp or ""):
        report.gaps.append(Gap("CHECK_TIMESTAMP", f"Check result has no timestamp: {link}", question="last"))
    if result and not result.command:
        report.gaps.append(Gap("CHECK_COMMAND", f"Check result has no command: {link}", question="last"))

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
