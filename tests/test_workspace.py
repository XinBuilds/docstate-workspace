from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from docstate_workspace.audit import run_check
from docstate_workspace.cli import main
from docstate_workspace.contract import audit
from docstate_workspace.walktest import walktest


def _body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2].lstrip("\n")
    return text


class WorkspaceTest(unittest.TestCase):
    def test_init_creates_passing_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = main(["init", tmp, "--name", "Demo"])
            self.assertEqual(rc, 0, out.getvalue())
            root = Path(tmp)
            for name in ("README.md", "CONTEXT.md", "CHANGELOG.md", "checks/workspace.md"):
                self.assertTrue((root / name).is_file(), name)
            report = audit(root)
            self.assertTrue(report.ok, report.to_dict())
            self.assertIn("Demo", (root / "README.md").read_text(encoding="utf-8"))

    def test_init_chinese_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = main(["init", tmp, "--lang", "zh"])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertTrue(audit(Path(tmp)).ok)

    def test_init_refuses_existing_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "README.md").write_text("# existing\n", encoding="utf-8")
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                rc = main(["init", tmp])
            self.assertEqual(rc, 1)
            self.assertIn("already exists", err.getvalue())

    def test_audit_missing_next(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["init", tmp]), 0)
            readme = Path(tmp) / "README.md"
            readme.write_text(readme.read_text(encoding="utf-8").replace("## Next action", "## Removed"), encoding="utf-8")
            report = audit(Path(tmp))
            self.assertFalse(report.ok)
            self.assertIn("NO_NEXT_ACTION", [gap.code for gap in report.gaps])

    def test_check_writes_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["init", tmp]), 0)
            readme = Path(tmp) / "README.md"
            readme.write_text(readme.read_text(encoding="utf-8").replace("## Next action", "## Removed"), encoding="utf-8")
            report, out = run_check(Path(tmp))
            self.assertFalse(report.ok)
            first = _body(out).splitlines()[0]
            self.assertTrue(first.startswith("fail:"), first)

    def test_walktest_writes_result(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["init", tmp]), 0)
            report, out, ok = walktest(Path(tmp))
            self.assertTrue(ok, report.to_dict())
            first = _body(out).splitlines()[0]
            self.assertEqual(first, "pass")
            self.assertIn("## Q1 where", out.read_text(encoding="utf-8"))

    def test_walktest_fails_without_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["init", tmp]), 0)
            (Path(tmp) / "checks/workspace.md").unlink()
            report, out, ok = walktest(Path(tmp))
            self.assertFalse(ok)
            first = _body(out).splitlines()[0]
            self.assertTrue(first.startswith("fail:"), first)

    def test_synonym_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                """# Synonym demo

## 当前阶段

- 阶段：Phase 1

## 下一验证动作

- 复核 short.md

## 最近一次检查

[check.md](check.md)
""",
                encoding="utf-8",
            )
            (root / "CONTEXT.md").write_text("# Stage contracts\n", encoding="utf-8")
            (root / "check.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## 不符项\n\n- 无\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertTrue(report.ok, report.to_dict())
            self.assertIn("Phase 1", report.where or "")
            self.assertIn("复核 short.md", report.next_action or "")

    def test_audit_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["init", tmp, "--name", "JsonDemo"]), 0)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["audit", tmp, "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["answers"]["where"], "Step: S0 / setup")


if __name__ == "__main__":
    unittest.main()
