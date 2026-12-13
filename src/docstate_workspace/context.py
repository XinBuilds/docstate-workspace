"""Draft a CONTEXT.md from project evidence.

``--suggest`` is read-only: it scans the control page, directories, and check
artifacts, then prints candidate stages with sources and open questions.

``--write`` writes a skeleton of TODOs and candidates. It never asserts a stage
boundary, input, output, or check that the project has not already shown.
"""

from __future__ import annotations

import json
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
    "serve": ("operate", "服务 / Serve"),
    "server": ("operate", "服务 / Serve"),
    "start": ("operate", "启动 / Start"),
    "run": ("operate", "运行 / Run"),
    "watch": ("review", "观察 / Watch"),
    "observe": ("review", "观察 / Observe"),
    "migrate": ("operate", "迁移 / Migrate"),
    "seed": ("build", "种子 / Seed"),
    "analyze": ("build", "分析 / Analyze"),
    "report": ("build", "报告 / Report"),
    "forecast": ("build", "预测 / Forecast"),
    "extract": ("build", "抽取 / Extract"),
    "split": ("build", "拆分 / Split"),
    "repair": ("build", "修复 / Repair"),
    "merge": ("build", "合并 / Merge"),
    "apply": ("operate", "应用 / Apply"),
    "record": ("operate", "录制 / Record"),
}

BUILD_GROUP_VERBS = {"build", "generate", "render", "extract", "split", "repair", "merge", "seed"}

SCRIPT_SUFFIXES = (".py", ".mjs", ".js", ".sh", ".ts")

EXTERNAL_ENTRY_DIRS = {"scripts", "tools", "bin", "deploy"}
TEST_SCRIPT = re.compile(r"^(?:selftest_|test_)|_test\.py$|\.(?:test|spec)\.[cm]?[jt]s$")

HEADING_STOPWORDS = (
    "方式", "日期", "结构", "清单", "说明", "记录", "事项", "条件", "客户",
    "价值", "假设", "目录", "交付物", "文档", "链接", "参考", "附录", "版本",
    "历史", "变更", "状态", "地图", "索引", "入口", "概览", "定义", "目标",
    "问题", "风险", "边界", "限制", "依赖", "交付", "下一步", "当前", "恢复",
)

HEADING_PREFIX = re.compile(
    r"^(?:S\d+[.、:：]?\s*|\d+[.、:：)]\s*|步骤\s*\d+[.：:]?\s*|阶段\s*\d+[.：:]?\s*|Step\s*\d+[.:]?\s*)",
    re.IGNORECASE,
)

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
    external_roots: list[str] = field(default_factory=list)
    undocumented_external_scripts: list[str] = field(default_factory=list)
    undocumented_total: int = 0

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "control_page": self.control_page,
            "current_step": self.current_step,
            "stages": [asdict(stage) for stage in self.stages],
            "checks": self.checks,
            "open_questions": self.open_questions,
            "scanned": self.scanned,
            "external_roots": self.external_roots,
            "undocumented_external_scripts": self.undocumented_external_scripts,
            "undocumented_total": self.undocumented_total,
        }


def _normalize_heading(text: str) -> str:
    text = re.sub(r"^[#*\s]+", "", text).strip()
    text = re.sub(r"^[^\w\u4e00-\u9fff]+", "", text)
    return HEADING_PREFIX.sub("", text).strip()


def _stage_from_heading(text: str) -> tuple[str, str] | None:
    normalized = _normalize_heading(text)
    if not normalized or len(normalized) > 24:
        return None
    if any(word in normalized for word in HEADING_STOPWORDS):
        return None
    lower = normalized.lower()
    for kind, words in STAGE_KEYWORDS.items():
        for word in words:
            if lower.startswith(word.lower()):
                return kind, normalized
    return None


def _exists(root: Path, *names: str) -> list[str]:
    return [name for name in names if (root / name).exists()]


def _check_candidates(root: Path, text: str, external_roots: list[Path] | None = None) -> list[str]:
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
        stripped = re.sub(r"^[-*]\s+", "", line.strip()).strip("`")
        if re.match(r"^(python3?|node|npm|pytest|sh|dsw)\b", stripped, re.IGNORECASE) and re.search(
            r"\b(check|test|verify|selftest|acceptance)\b", stripped, re.IGNORECASE
        ):
            found.append(stripped)
    for ext in external_roots or []:
        for base in ("scripts", "tools", "bin"):
            directory = ext / base
            if not directory.is_dir():
                continue
            for path in sorted(directory.rglob("*")):
                if not path.is_file():
                    continue
                if "__pycache__" in path.parts or path.suffix not in SCRIPT_SUFFIXES:
                    continue
                lower = path.name.lower()
                if any(word in lower for word in ("check", "verify", "selftest", "acceptance", "status")):
                    found.append(str(path.relative_to(ext)))
    out: list[str] = []
    for item in found:
        if item not in out:
            out.append(item)
    return out[:10]


def _script_paths(root: Path, text: str) -> list[str]:
    found: list[str] = []
    for base in ("scripts", "tools", "bin", "deploy", "tests", "src", "app", "lib"):
        directory = root / base
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if path.is_file() and path.suffix in SCRIPT_SUFFIXES:
                found.append(str(path.relative_to(root)))
    for match in re.finditer(r"(?<![\w/])((?:[\w.-]+/)*[\w.-]+\.(?:py|mjs|js|sh|ts))", text):
        item = match.group(1)
        if "/" not in item and not (root / item).exists():
            continue
        found.append(item)
    out: list[str] = []
    for item in found:
        if "node_modules/" in item or item.startswith("/"):
            continue
        if item not in out:
            out.append(item)
    return out


def _external_roots(root: Path, text: str) -> list[Path]:
    raw: set[str] = set()
    patterns = (
        r"(?<![\w/])((?:[\w.-]+/)*projects/[\w.-]+)",
        r"(?<![\w/])((?:[\w.-]+/)*lui-vault-external/projects/[\w.-]+)",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            raw.add(match.group(1))
    roots: list[Path] = []
    for item in raw:
        if "://" in item or item.startswith("/"):
            continue
        for base in [root] + list(root.parents)[:6]:
            path = (base / item).resolve()
            if path.is_dir() and path != root and path not in roots:
                roots.append(path)
                break
    return roots


def _undocumented_external_scripts(roots: list[Path], text: str) -> tuple[list[str], int]:
    found: list[str] = []
    for ext in roots:
        for rel in _script_paths(ext, ""):
            top = rel.split("/", 1)[0]
            if top not in EXTERNAL_ENTRY_DIRS:
                continue
            name = Path(rel).name
            if TEST_SCRIPT.search(name):
                continue
            if _script_verb(rel) is None:
                continue
            if rel in text or name in text:
                continue
            found.append(f"{ext.name}/{rel}")
    unique = sorted(set(found))
    return unique[:12], len(unique)


def _script_verb(path: str) -> str | None:
    stem = Path(path).stem.lower()
    tokens = [token for token in re.split(r"[-_.]", stem) if token]
    for token in tokens:
        if token in SCRIPT_VERBS:
            return token
    return None


def _script_command(path: str) -> str:
    if path.endswith(".py"):
        return f"python3 {path}"
    if path.endswith((".mjs", ".js")):
        return f"node {path}"
    if path.endswith(".sh"):
        return f"sh {path}"
    return ""


def _add_script_stage(groups: dict[str, Stage], path: str, text: str, root: Path) -> None:
    verb = _script_verb(path)
    if verb is None:
        return
    kind, label = SCRIPT_VERBS[verb]
    if kind == "validate":
        key, name = "validate", "验证 / Validate"
    elif kind == "build" and verb in BUILD_GROUP_VERBS:
        key, name = "build", "构建 / Build"
    else:
        key, name = f"{kind}:{verb}", label
    stage = groups.get(key)
    if stage is None:
        stage = Stage(kind=kind, name=name, confidence="low")
        groups[key] = stage
    if path not in stage.sources:
        stage.sources.append(path)
    if path in text and "README.md" not in stage.sources:
        stage.sources.append("README.md")
    exists = (root / path).exists()
    confidence = "high" if exists and path in text else "medium" if (exists or path in text) else "low"
    rank = {"low": 0, "medium": 1, "high": 2}
    if rank[confidence] > rank[stage.confidence]:
        stage.confidence = confidence
    if kind == "validate" and not re.search(r"(^test_|_test\.py$|\.test\.[cm]?js$|\.spec\.[cm]?js$)", path):
        command = _script_command(path)
        if command and command not in stage.checks:
            stage.checks.append(command)


def _has_pytest(root: Path) -> bool:
    if (root / "tests").is_dir():
        return True
    if any((root / name).is_file() for name in ("pytest.ini", "tox.ini")):
        return True
    for name in ("pyproject.toml", "setup.cfg"):
        path = root / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "[tool.pytest" in text or "[tool:pytest]" in text:
            return True
    return False


def _package_scripts(root: Path) -> list[tuple[str, str]]:
    path = root / "package.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if not isinstance(scripts, dict):
        return []
    return [
        (name, command)
        for name, command in scripts.items()
        if isinstance(name, str) and isinstance(command, str)
    ]


def _add_package_stage(groups: dict[str, Stage], name: str, command: str) -> None:
    verb = _script_verb(name)
    if verb is None and re.search(r"\b(test|check|verify|selftest)\b", command, re.IGNORECASE):
        verb = "test"
    if verb is None:
        return
    kind, label = SCRIPT_VERBS[verb]
    if kind == "validate":
        key, stage_name = "validate", "验证 / Validate"
    elif kind == "build" and verb in BUILD_GROUP_VERBS:
        key, stage_name = "build", "构建 / Build"
    else:
        key, stage_name = f"{kind}:{verb}", label
    stage = groups.get(key)
    if stage is None:
        stage = Stage(kind=kind, name=stage_name, confidence="medium")
        groups[key] = stage
    source = f"package.json:scripts.{name}"
    if source not in stage.sources:
        stage.sources.append(source)
    if kind == "validate":
        check = f"npm run {name}"
        if check not in stage.checks:
            stage.checks.append(check)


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


def suggest_context(root: Path, *, external_roots: list[Path] | None = None) -> Suggestion:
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
    roots: list[Path] = []
    for candidate in external_roots or []:
        path = Path(candidate).resolve()
        if path.is_dir() and path not in roots:
            roots.append(path)
    if not roots:
        roots = _external_roots(root, text)

    checks = _check_candidates(root, text, roots)
    stages: dict[str, Stage] = {}

    for _, heading in _readme_headings(text):
        parsed = _stage_from_heading(heading)
        if parsed is None:
            continue
        kind, name = parsed
        stage = stages.get(kind)
        if stage is None:
            stage = Stage(kind=kind, name=name, sources=[f"{control.name} §{heading}"])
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
        _add_script_stage(script_stages, path, text, root)
    for name, command in _package_scripts(root):
        _add_package_stage(script_stages, name, command)
    validate = script_stages.get("validate")
    if validate:
        sources = " ".join(validate.sources)
        if re.search(r"\.(test|spec)\.[cm]?js", sources) and "node --test" not in validate.checks:
            validate.checks.append("node --test")
        if (
            re.search(r"(^|/)test_[^/]+\.py|_test\.py", sources)
            and _has_pytest(root)
            and "pytest" not in validate.checks
        ):
            validate.checks.append("pytest")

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
    undocumented, undocumented_total = _undocumented_external_scripts(roots, text)

    open_questions: list[str] = []
    if external_roots and not roots:
        open_questions.append("--external 指定的目录不存在；检查路径。")
    if undocumented_total:
        open_questions.append(
            f"外部工程区有 {undocumented_total} 个入口脚本未在控制页提到；确认归属或补控制页。"
        )
    if current is None:
        table = re.search(r"\|\s*project_stage\s*\|\s*`?([^|`\n]+)`?\s*\|", text)
        if table:
            open_questions.append(
                f"控制表有 project_stage={table.group(1).strip()}，但没有「当前步骤」；补一行步骤名/编号。"
            )
        else:
            open_questions.append("控制页没有明确的「当前步骤」；先补一行步骤名或编号。")
    if not checks:
        open_questions.append("没有找到检查候选；这个阶段用什么命令或人工清单判定通过？")
    if stages and all(stage.confidence != "high" for stage in stages.values()):
        has_script_evidence = any(
            any(
                source.startswith("package.json:") or source.endswith((".py", ".mjs", ".js", ".sh", ".ts"))
                for source in stage.sources
            )
            for stage in stages.values()
        )
        if has_script_evidence:
            open_questions.append("阶段部分来自脚本名/package.json，已标来源；请确认顺序与输入/输出。")
        else:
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
        external_roots=[str(path) for path in roots],
        undocumented_external_scripts=undocumented,
        undocumented_total=undocumented_total,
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
    if suggestion.external_roots:
        lines.extend(["", "external roots:"])
        lines.extend([f"  - {item}" for item in suggestion.external_roots])
    if suggestion.undocumented_external_scripts:
        total = suggestion.undocumented_total or len(suggestion.undocumented_external_scripts)
        lines.extend(["", f"undocumented external scripts (showing {len(suggestion.undocumented_external_scripts)} of {total}):"])
        lines.extend([f"  - {item}" for item in suggestion.undocumented_external_scripts])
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
    main_stages = [stage for stage in suggestion.stages if stage.confidence in {"high", "medium"}]
    low_stages = [stage for stage in suggestion.stages if stage.confidence == "low"]
    if not main_stages and low_stages:
        main_stages = low_stages
        low_stages = []
    if not main_stages:
        main_stages = [Stage(kind="build", name="主流程 / Main", confidence="low")]
    for stage in main_stages:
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
    if suggestion.undocumented_external_scripts:
        lines.append("## 未登记的外部脚本" if zh else "## Undocumented external scripts")
        lines.append("")
        total = suggestion.undocumented_total or len(suggestion.undocumented_external_scripts)
        if total > len(suggestion.undocumented_external_scripts):
            if zh:
                lines.append(f"- 共 {total} 个；下面只列按路径排序的前 {len(suggestion.undocumented_external_scripts)} 个。")
            else:
                lines.append(f"- {total} total; only the first {len(suggestion.undocumented_external_scripts)} by path are listed.")
            lines.append("")
        for script in suggestion.undocumented_external_scripts:
            if zh:
                lines.append(f"- `{script}`：控制页没提；确认属于哪个阶段，或补进控制页。")
            else:
                lines.append(f"- `{script}`: not mentioned in the control page; confirm the stage or document it.")
        lines.append("")
    lines.append("## 说明" if zh else "## Notes")
    lines.append("")
    if zh:
        lines.append("- 一次性动作（部署/安装）：TODO")
        lines.append("- 生成物 / 运行时产物：TODO")
        lines.append("- 域检查：`checks/latest.md`；工作区检查：`checks/workspace.md`")
    else:
        lines.append("- One-time actions (deploy/install): TODO")
        lines.append("- Generated / runtime artifacts: TODO")
        lines.append("- Domain check: `checks/latest.md`; workspace check: `checks/workspace.md`")
    lines.append("")
    if low_stages:
        lines.append("## 待确认候选" if zh else "## Low-confidence candidates")
        lines.append("")
        for stage in low_stages:
            sources = "、".join(stage.sources) or "TODO"
            if zh:
                lines.append(f"- {stage.name}（{stage.kind}）：{sources}")
            else:
                lines.append(f"- {stage.name} ({stage.kind}): {sources}")
        lines.append("")
    lines.append("## 待确认" if zh else "## Open questions")
    lines.append("")
    lines.extend([f"- {item}" for item in suggestion.open_questions] or ["- TODO"])
    lines.append("")
    lines.append("填完后运行 `dsw audit .` 和 `dsw walktest .`。" if zh else "After filling, run `dsw audit .` and `dsw walktest .`.")
    return "\n".join(lines).rstrip() + "\n"


def write_context(
    root: Path,
    *,
    force: bool = False,
    dry_run: bool = False,
    lang: str | None = None,
    external_roots: list[Path] | None = None,
    strict: bool = False,
) -> tuple[int, str, str]:
    """Return (exit_code, path, content_or_message)."""
    root = root.resolve()
    suggestion = suggest_context(root, external_roots=external_roots)
    if suggestion.control_page is None:
        return 2, str(root / "CONTEXT.md"), "no control page (README.md or CONTEXT.md); cannot draft CONTEXT.md"
    target = root / "CONTEXT.md"
    if target.exists() and not force:
        return 1, str(target), "CONTEXT.md already exists; use --force to overwrite"
    content = render_skeleton(suggestion, lang=lang)
    code = 1 if strict and suggestion.undocumented_external_scripts else 0
    if dry_run:
        return code, str(target), content
    target.write_text(content, encoding="utf-8")
    return code, str(target), content


PATH_TOKEN = re.compile(r"`([^`\n]+)`")
GENERATED_PREFIXES = (
    "runs/", "out/", "dist/", "build/", "node_modules/", ".venv/",
    "audit/", "staging/", "attempts/", "signoff/", "promote/", "acceptance/",
)


def _path_tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for match in PATH_TOKEN.finditer(text):
        token = match.group(1).strip()
        if not token or token in tokens:
            continue
        if any(char in token for char in "<>*?|$~ ") or token.startswith(("--", "/")):
            continue
        if token.startswith(("http://", "https://", "mailto:")):
            continue
        if token.startswith(GENERATED_PREFIXES):
            continue
        if "/" not in token and token not in {"README.md", "CONTEXT.md", "WORKSPACE.md", "CHANGELOG.md"}:
            continue
        if "/" not in token and Path(token).suffix not in {
            ".py", ".md", ".json", ".toml", ".yaml", ".yml", ".sh", ".mjs", ".js", ".ts", ".txt"
        }:
            continue
        tokens.append(token)
    return tokens


def check_context(root: Path, *, external_roots: list[Path] | None = None) -> list[tuple[str, list[str]]]:
    """Return (token, tried paths) for backticked paths that do not exist."""
    root = root.resolve()
    target = root / "CONTEXT.md"
    if not target.is_file():
        raise FileNotFoundError(f"CONTEXT.md not found: {target}")
    text = target.read_text(encoding="utf-8")
    roots: list[Path] = []
    for candidate in external_roots or []:
        path = Path(candidate).resolve()
        if path.is_dir() and path not in roots:
            roots.append(path)
    if not roots:
        roots = _external_roots(root, text)
    missing: list[tuple[str, list[str]]] = []
    for token in _path_tokens(text):
        tried = [root / token] + [external / token for external in roots]
        if any(candidate.exists() for candidate in tried):
            continue
        missing.append((token, [str(candidate) for candidate in tried]))
    return missing
