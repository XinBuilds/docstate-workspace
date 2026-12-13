"""Draft a CONTEXT.md from project evidence.

``--suggest`` is read-only: it scans the control page, directories, and check
artifacts, then prints candidate stages with sources and open questions.

``--write`` writes a skeleton of TODOs and candidates. It never asserts a stage
boundary, input, output, or check that the project has not already shown.
"""

from __future__ import annotations

import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .contract import find_control, parse_check

STAGE_KEYWORDS = {
    "research": ("研究", "调研", "探索", "research", "discovery"),
    "design": ("设计", "方案", "design"),
    "build": ("实现", "构建", "开发", "build", "development"),
    "validate": ("验证", "验收", "测试", "validate", "test", "acceptance"),
    "release": ("发布", "分发", "release", "publish", "distribution"),
    "operate": ("运行", "运营", "监控", "operate", "ops"),
    "review": ("复盘", "评审", "review", "retrospective"),
}

STAGE_LABELS = {
    "research": ("研究", "Research"),
    "design": ("设计", "Design"),
    "build": ("构建", "Build"),
    "validate": ("验证", "Validate"),
    "release": ("发布", "Release"),
    "operate": ("运行", "Operate"),
    "review": ("复盘", "Review"),
}

SKIP_DIRS = {".git", "node_modules", "archive", "dist", "build", "__pycache__", ".venv"}

SCRIPT_VERBS = {
    "fetch": ("collect", "采集 / Fetch"),
    "refresh": ("collect", "刷新 / Refresh"),
    "collect": ("collect", "采集 / Collect"),
    "pull": ("collect", "拉取 / Pull"),
    "backfill": ("collect", "回填 / Backfill"),
    "generate": ("build", "生成 / Generate"),
    "build": ("build", "构建 / Build"),
    "render": ("build", "渲染 / Render"),
    "export": ("build", "导出 / Export"),
    "import": ("operate", "导入 / Import"),
    "sync": ("operate", "同步 / Sync"),
    "notify": ("operate", "通知 / Notify"),
    "check": ("validate", "检查 / Check"),
    "verify": ("validate", "校验 / Verify"),
    "test": ("validate", "测试 / Test"),
    "selftest": ("validate", "自检 / Selftest"),
    "deploy": ("release", "部署 / Deploy"),
    "install": ("release", "安装 / Install"),
    "publish": ("release", "发布 / Publish"),
}

SCRIPT_SUFFIXES = (".py", ".mjs", ".js", ".sh", ".ts")

STAGE_ORDER = {
    "research": 0,
    "design": 1,
    "collect": 2,
    "build": 3,
    "validate": 4,
    "release": 5,
    "operate": 6,
    "review": 7,
}


@dataclass
class Stage:
    kind: str
    name: str
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    confidence: str = "low"


@dataclass
class Suggestion:
    root: str
    control_page: str | None
    current_step: str | None
    stages: list[Stage]
    checks: list[str]
    open_questions: list[str]
    scanned: list[str]

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "control_page": self.control_page,
            "current_step": self.current_step,
            "stages": [asdict(stage) for stage in self.stages],
            "checks": self.checks,
            "open_questions": self.open_questions,
            "scanned": self.scanned,
        }


def _kind_of(text: str) -> str | None:
    lower = text.lower()
    for kind, words in STAGE_KEYWORDS.items():
        if any(word.lower() in lower for word in words):
            return kind
    return None


def _exists(root: Path, *names: str) -> list[str]:
    return [name for name in names if (root / name).exists()]


def _check_candidates(root: Path, text: str) -> list[str]:
    found: list[str] = []
    checks_dir = root / "checks"
    if checks_dir.is_dir():
        for path in sorted(checks_dir.glob("*.md")):
            if path.name == "walktest.md":
                continue
            found.append(str(path.relative_to(root)))
            parsed = parse_check(path)
            if parsed and parsed.command:
                found.append(parsed.command)
    tests_dir = root / "tests"
    if tests_dir.is_dir():
        found.append("tests/")
    for base in ("scripts", "tools", "bin"):
        directory = root / base
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            lower = path.name.lower()
            if any(word in lower for word in ("check", "verify", "selftest", "acceptance")):
                found.append(str(path.relative_to(root)))
    for line in text.splitlines():
        stripped = line.strip().strip("`")
        if re.match(r"^(python3?|node|npm|pytest|sh|dsw)\b", stripped, re.IGNORECASE) and re.search(
            r"check|test|verify|selftest|acceptance", stripped, re.IGNORECASE
        ):
            found.append(stripped)
    out: list[str] = []
    for item in found:
        if item not in out:
            out.append(item)
    return out[:10]


def _script_paths(root: Path, text: str) -> list[str]:
    found: list[str] = []
    for base in ("scripts", "tools", "bin", "deploy", "tests"):
        directory = root / base
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix in SCRIPT_SUFFIXES:
                found.append(str(path.relative_to(root)))
    for match in re.finditer(r"(?<![\w/])((?:[\w.-]+/)*[\w.-]+\.(?:py|mjs|js|sh|ts))", text):
        found.append(match.group(1))
    out: list[str] = []
    for item in found:
        if "node_modules/" in item or item.startswith("/"):
            continue
        if item not in out:
            out.append(item)
    return out


def _script_verb(path: str) -> str | None:
    stem = Path(path).stem.lower()
    tokens = [token for token in re.split(r"[-_.]", stem) if token]
    for token in tokens:
        if token in SCRIPT_VERBS:
            return token
    for verb in SCRIPT_VERBS:
        if verb in stem:
            return verb
    return None


def _script_stage(path: str, text: str, root: Path) -> Stage | None:
    verb = _script_verb(path)
    if verb is None:
        return None
    kind, label = SCRIPT_VERBS[verb]
    sources = [path]
    if path in text:
        sources.append("README.md")
    confidence = "high" if (root / path).exists() else "medium" if path in text else "low"
    checks: list[str] = []
    if kind == "validate":
        if path.endswith(".py"):
            checks.append(f"python3 {path}")
        elif path.endswith((".mjs", ".js")):
            checks.append(f"node {path}")
        elif path.endswith(".sh"):
            checks.append(f"sh {path}")
    return Stage(kind=kind, name=label, checks=checks, sources=sources, confidence=confidence)


def _readme_headings(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for match in re.finditer(r"^(#{2,3})\s+(.+)$", text, re.MULTILINE):
        out.append((match.group(1), match.group(2).strip()))
    return out


def _current_step(text: str) -> str | None:
    match = re.search(r"^##\s+.*(当前步骤|当前阶段|当前状态|现在是什么状态|Current step|Current phase|Current status).*$", text, re.MULTILINE)
    if not match:
        return None
    rest = text[match.end():]
    for line in rest.splitlines():
        value = line.strip()
        if not value:
            continue
        if value.startswith("## "):
            break
        if value.startswith("|") or value.startswith(">"):
            continue
        value = re.sub(r"^[-*]\s+", "", value)
        return re.sub(r"^(步骤|Step)\s*[：:]\s*", "", value, flags=re.IGNORECASE)
    return None


def suggest_context(root: Path) -> Suggestion:
    root = root.resolve()
    control = find_control(root)
    if control is None:
        return Suggestion(
            root=str(root),
            control_page=None,
            current_step=None,
            stages=[],
            checks=[],
            open_questions=["No control page (README.md or CONTEXT.md). Add one before drafting CONTEXT.md."],
            scanned=[],
        )

    text = control.read_text(encoding="utf-8")
    checks = _check_candidates(root, text)
    stages: dict[str, Stage] = {}

    for _, heading in _readme_headings(text):
        kind = _kind_of(heading)
        if not kind:
            continue
        stage = stages.get(kind)
        if stage is None:
            stage = Stage(kind=kind, name=heading, sources=[f"{control.name} §{heading}"])
            stages[kind] = stage
        elif f"{control.name} §{heading}" not in stage.sources:
            stage.sources.append(f"{control.name} §{heading}")

    dir_hints = {
        "research": ("research",),
        "design": ("design", "schema"),
        "build": ("src", "lib", "app", "development"),
        "validate": ("validation", "tests", "checks"),
        "release": ("dist", "deploy"),
        "operate": ("deploy",),
        "review": ("development",),
    }
    for kind, names in dir_hints.items():
        existing = _exists(root, *names)
        if existing:
            stage = stages.get(kind)
            if stage is None:
                zh, en = STAGE_LABELS[kind]
                stage = Stage(kind=kind, name=f"{zh} / {en}", confidence="medium")
                stages[kind] = stage
            for name in existing:
                if name not in stage.inputs:
                    stage.inputs.append(name + "/")
                if name not in stage.sources:
                    stage.sources.append(name + "/")

    script_stages: dict[str, Stage] = {}
    for path in _script_paths(root, text):
        stage = _script_stage(path, text, root)
        if stage is None:
            continue
        if any(existing.name == stage.name for existing in list(stages.values()) + list(script_stages.values())):
            stage.name = f"{stage.name}（{Path(path).name}）"
        script_stages[f"script:{path}"] = stage

    if script_stages:
        script_kinds = {stage.kind for stage in script_stages.values()}
        for key in list(stages):
            stage = stages[key]
            if stage.kind in script_kinds and stage.kind not in {"design", "research"}:
                del stages[key]
        stages.update(script_stages)

    for stage in stages.values():
        if stage.inputs:
            stage.confidence = "high" if stage.sources and any("§" in source for source in stage.sources) else "medium"
        if stage.kind == "validate" and checks:
            stage.checks.extend(checks[:6])
        if stage.kind == "release":
            stage.outputs.extend(_exists(root, "dist") and ["dist/"] or [])
        if stage.kind == "build":
            stage.outputs.extend(_exists(root, "dist", "build") or [])

    current = _current_step(text)
    open_questions: list[str] = []
    if current is None:
        open_questions.append("控制页没有明确的「当前步骤」；先补一行步骤名或编号。")
    if not checks:
        open_questions.append("没有找到检查候选；这个阶段用什么命令或人工清单判定通过？")
    if stages and all(stage.confidence != "high" for stage in stages.values()):
        open_questions.append("阶段是从目录推断的，README 没有明确的阶段标题；请确认阶段划分。")
    for stage in stages.values():
        if not stage.inputs:
            open_questions.append(f"阶段「{stage.name}」的输入还不明确；列出确切路径和「不要读」的文件。")
        if not stage.outputs and stage.kind not in {"operate"}:
            open_questions.append(f"阶段「{stage.name}」的产出还不明确。")
        if not stage.checks and stage.kind != "validate":
            open_questions.append(f"阶段「{stage.name}」的检查还不明确。")
    if (root / "CONTEXT.md").exists():
        open_questions.append("已有 CONTEXT.md；--write 会拒绝覆盖，除非加 --force。")
    if not stages:
        open_questions.append("没有从 README 标题或目录中识别出阶段；先手工列出阶段，再跑 --write。")

    return Suggestion(
        root=str(root),
        control_page=control.name,
        current_step=current,
        stages=sorted(stages.values(), key=lambda stage: (STAGE_ORDER.get(stage.kind, 99), stage.name)),
        checks=checks,
        open_questions=open_questions[:6],
        scanned=[control.name] + sorted(
            name for name in ("research", "design", "development", "validation", "checks", "tests", "scripts", "schema", "dist", "deploy") if (root / name).exists()
        ),
    )


def render_suggestion(suggestion: Suggestion) -> str:
    lines = [
        f"=== dsw context --suggest: {suggestion.root} ===",
        f"control: {suggestion.control_page or '(none)'}",
        f"current step: {suggestion.current_step or '(missing)'}",
        "",
        "stages:",
    ]
    if not suggestion.stages:
        lines.append("  (none)")
    for stage in suggestion.stages:
        lines.append(f"  - {stage.name} [{stage.kind}, {stage.confidence}]")
        lines.append(f"    inputs: {', '.join(stage.inputs) or 'TODO'}")
        lines.append(f"    outputs: {', '.join(stage.outputs) or 'TODO'}")
        lines.append(f"    checks: {', '.join(stage.checks) or 'TODO'}")
        lines.append(f"    sources: {', '.join(stage.sources) or 'TODO'}")
    lines.extend(["", "check candidates:"])
    lines.extend([f"  - {item}" for item in suggestion.checks] or ["  (none)"])
    lines.extend(["", "open questions:"])
    lines.extend([f"  - {item}" for item in suggestion.open_questions] or ["  (none)"])
    return "\n".join(lines)


def _is_zh(text: str, lang: str | None) -> bool:
    if lang == "zh":
        return True
    if lang == "en":
        return False
    return any("\u4e00" <= char <= "\u9fff" for char in text)


def render_skeleton(suggestion: Suggestion, lang: str | None = None) -> str:
    control_text = ""
    if suggestion.control_page:
        control = Path(suggestion.root) / suggestion.control_page
        if control.is_file():
            control_text = control.read_text(encoding="utf-8")
    zh = _is_zh(control_text, lang)
    title = "# 阶段契约（草稿）" if zh else "# Stage contract (draft)"
    note = (
        "> 由 `dsw context --write` 生成。这里是骨架，不是事实；每个 TODO 由人/agent 补齐，并用 `dsw audit` 验收。"
        if zh
        else "> Generated by `dsw context --write`. This is a skeleton, not a fact; fill each TODO and verify with `dsw audit`."
    )
    lines = [title, "", note, ""]
    current = suggestion.current_step or "TODO"
    lines.append(f"当前阶段：{current}" if zh else f"Current stage: {current}")
    lines.append("")
    if not suggestion.stages:
        stages = [Stage(kind="build", name="主流程 / Main", confidence="low")]
    else:
        stages = suggestion.stages
    for stage in stages:
        lines.append(f"## {stage.name}")
        lines.append("")
        inputs = "、".join(f"`{item}`" for item in stage.inputs)
        outputs = "、".join(f"`{item}`" for item in stage.outputs)
        checks = "、".join(f"`{item}`" for item in stage.checks)
        sources = "、".join(stage.sources) or "TODO"
        input_hint = f"（候选：{inputs}）" if inputs else ""
        output_hint = f"（候选：{outputs}）" if outputs else ""
        check_hint = f"（候选：{checks}）" if checks else ""
        if zh:
            lines.append(f"- 输入：TODO{input_hint}")
            lines.append("- 不要读：TODO")
            lines.append("- 做什么：TODO")
            lines.append(f"- 产出：TODO{output_hint}")
            lines.append(f"- 检查：TODO{check_hint}")
            lines.append(f"- 来源：{sources}")
        else:
            lines.append(f"- Input: TODO{input_hint}")
            lines.append("- Do not read: TODO")
            lines.append("- Do: TODO")
            lines.append(f"- Output: TODO{output_hint}")
            lines.append(f"- Check: TODO{check_hint}")
            lines.append(f"- Sources: {sources}")
        lines.append("")
    lines.append("## 待确认" if zh else "## Open questions")
    lines.append("")
    lines.extend([f"- {item}" for item in suggestion.open_questions] or ["- TODO"])
    lines.append("")
    lines.append("填完后运行 `dsw audit .` 和 `dsw walktest .`。" if zh else "After filling, run `dsw audit .` and `dsw walktest .`.")
    return "\n".join(lines).rstrip() + "\n"


def write_context(root: Path, *, force: bool = False, dry_run: bool = False, lang: str | None = None) -> tuple[int, str, str]:
    """Return (exit_code, path, content_or_message)."""
    root = root.resolve()
    suggestion = suggest_context(root)
    if suggestion.control_page is None:
        return 2, str(root / "CONTEXT.md"), "no control page (README.md or CONTEXT.md); cannot draft CONTEXT.md"
    target = root / "CONTEXT.md"
    if target.exists() and not force:
        return 1, str(target), "CONTEXT.md already exists; use --force to overwrite"
    content = render_skeleton(suggestion, lang=lang)
    if dry_run:
        return 0, str(target), content
    target.write_text(content, encoding="utf-8")
    return 0, str(target), content
