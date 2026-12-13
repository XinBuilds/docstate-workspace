"""Run an explicit check command and write a provenance-bearing check result."""

from __future__ import annotations

import hashlib
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from .contract import _git_output


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def record_check(
    root: Path,
    command: str,
    *,
    cwd: Path | None = None,
    timeout: int = 300,
    path: str = "checks/latest.md",
) -> tuple[int, Path, str]:
    root = root.resolve()
    run_cwd = (cwd or root).resolve()
    started = datetime.now(timezone.utc)
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=run_cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        code = proc.returncode
        output = (proc.stdout or "") + (proc.stderr or "")
        verdict = "pass" if code == 0 else f"fail: exit {code}"
    except subprocess.TimeoutExpired as exc:
        code = 124
        output = ((exc.stdout or "") if isinstance(exc.stdout, str) else "") + (
            (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        )
        verdict = f"fail: timeout after {timeout}s"
    duration_ms = int((datetime.now(timezone.utc) - started).total_seconds() * 1000)
    output_sha = hashlib.sha256(output.encode("utf-8", errors="replace")).hexdigest()
    head = _git_output(run_cwd, "rev-parse", "HEAD")
    dirty = "true" if _git_output(run_cwd, "status", "--porcelain") else "false"
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        cwd_display = str(run_cwd.relative_to(root))
    except ValueError:
        cwd_display = str(run_cwd)
    lines = [
        "---",
        'title: "Latest domain check"',
        f"created: {date.today().isoformat()}",
        "---",
        verdict,
        f"{_now()} · {command}",
        f"cwd: {cwd_display}",
        f"head: {head}",
        f"dirty: {dirty}",
        f"duration_ms: {duration_ms}",
        f"output_sha256: {output_sha}",
        "",
        "## Failures",
        "",
    ]
    if code == 0:
        lines.append("- none")
    else:
        lines.append(f"- command exited {code}")
    lines.extend(["", "## Output", "", "```text"])
    lines.extend(output.rstrip().splitlines()[-80:])
    lines.extend(["```", ""])
    target.write_text("\n".join(lines), encoding="utf-8")
    return code, target, verdict
