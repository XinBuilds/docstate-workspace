"""Create a minimal, self-describing project workspace."""

from __future__ import annotations

from datetime import date
from importlib.resources import files
from pathlib import Path

from .audit import run_check


def _template(lang: str, name: str) -> str:
    if lang not in {"en", "zh"}:
        raise ValueError(f"unsupported language: {lang}")
    return files("docstate_workspace").joinpath("templates", lang, name).read_text(encoding="utf-8")


def init_project(root: Path, *, name: str | None = None, stage: str = "idea", lang: str = "en", force: bool = False):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    readme = root / "README.md"
    if readme.exists() and not force:
        raise FileExistsError(f"README.md already exists: {readme} (use --force to overwrite)")

    project_name = name or root.name
    today = date.today().isoformat()
    values = {"name": project_name, "stage": stage, "date": today}

    for filename in ("README.md", "CONTEXT.md"):
        text = _template(lang, filename)
        for key, value in values.items():
            text = text.replace("{{" + key + "}}", value)
        (root / filename).write_text(text, encoding="utf-8")

    changelog = root / "CHANGELOG.md"
    if not changelog.exists() or force:
        changelog.write_text(
            f"# Changelog\n\n## {today} — initialized\n\n- Created with `dsw init`.\n",
            encoding="utf-8",
        )

    report, out = run_check(root)
    return report, out
