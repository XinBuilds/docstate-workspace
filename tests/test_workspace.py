from __future__ import annotations

import io
import json
import os
import subprocess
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

    def test_fix_creates_check_and_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## Current step\n\n- Step: S0\n\n## Next action\n\n- Do the thing\n",
                encoding="utf-8",
            )
            self.assertEqual(main(["audit", tmp, "--fix"]), 0)
            self.assertTrue((root / "checks/workspace.md").is_file())
            self.assertIn("checks/workspace.md", (root / "README.md").read_text(encoding="utf-8"))
            self.assertTrue(audit(root).ok)

            before_readme = (root / "README.md").read_text(encoding="utf-8")
            before_check = (root / "checks/workspace.md").read_text(encoding="utf-8")
            self.assertEqual(main(["audit", tmp, "--fix"]), 0)
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), before_readme)
            self.assertEqual((root / "checks/workspace.md").read_text(encoding="utf-8"), before_check)

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["audit", tmp, "--fix", "--dry-run"]), 0)
            self.assertIn("NO CHANGES", buf.getvalue())

    def test_fix_links_existing_project_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## Current step\n\n- Step: S0\n\n## Next action\n\n- Do the thing\n",
                encoding="utf-8",
            )
            brief = root / "content/briefs/B-1"
            brief.mkdir(parents=True)
            (brief / "check.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            self.assertEqual(main(["audit", tmp, "--fix"]), 0)
            readme = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("content/briefs/B-1/check.md", readme)
            self.assertIn("checks/workspace.md", readme)
            self.assertTrue((root / "checks/workspace.md").is_file())
            report = audit(root)
            self.assertTrue(report.ok)
            self.assertIsNotNone(report.workspace_check)
            self.assertIsNotNone(report.domain_check)

    def test_fix_dry_run_does_not_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            original = "# Demo\n\n## Current step\n\n- Step: S0\n\n## Next action\n\n- Do the thing\n"
            readme.write_text(original, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["audit", tmp, "--fix", "--dry-run"]), 1)
            self.assertFalse((root / "checks").exists())
            self.assertEqual(readme.read_text(encoding="utf-8"), original)
            self.assertIn("CHANGES PLANNED", buf.getvalue())

    def test_fix_without_control_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["audit", tmp, "--fix"]), 2)
            self.assertIn("no control page", buf.getvalue())

    def test_fix_does_not_overwrite_broken_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = "# Demo\n\n## Current step\n\n- Step: S0\n\n## Next action\n\n- Do [check](checks/missing.md)\n"
            (root / "README.md").write_text(original, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["audit", tmp, "--fix"]), 1)
            readme = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("checks/missing.md", readme)
            self.assertIn("checks/workspace.md", readme)
            self.assertTrue((root / "checks/workspace.md").is_file())
            self.assertIn("domain check link is broken", buf.getvalue())
            report = audit(root)
            self.assertFalse(report.ok)
            self.assertIsNotNone(report.workspace_check)

    def test_next_item_experiment_heading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前阶段\n\n- 阶段：Phase 1\n\n## 下一项现实验证行动\n\n- 去现场验证\n\n[check.md](check.md)\n",
                encoding="utf-8",
            )
            (root / "check.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## 不符项\n\n- 无\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertTrue(report.ok, report.to_dict())
            self.assertIn("去现场验证", report.next_action or "")

    def test_audit_reports_workspace_and_domain_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## Current step\n\n- Step: S0\n\n## Next action\n\n- Do it\n\n"
                "[workspace](checks/workspace.md)\n\n[domain](content/check.md)\n",
                encoding="utf-8",
            )
            (root / "checks").mkdir()
            (root / "checks/workspace.md").write_text(
                "---\ntitle: workspace\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            (root / "content").mkdir()
            (root / "content/check.md").write_text(
                "---\ntitle: domain\n---\npass\n2026-12-13T00:00:00Z · python3 tests/selftest.py\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertTrue(report.ok, report.to_dict())
            self.assertEqual(report.workspace_check.kind, "workspace")
            self.assertEqual(report.domain_check.kind, "domain")
            codes = {gap.code for gap in report.gaps}
            self.assertNotIn("NO_WORKSPACE_CHECK", codes)
            self.assertNotIn("NO_DOMAIN_CHECK", codes)

    def test_dry_run_requires_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                self.assertEqual(main(["audit", tmp, "--dry-run"]), 2)
            self.assertIn("requires --fix", err.getvalue())

    def test_context_suggest_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 研究方法\n\n...\n\n## 验证与验收\n\n...\n",
                encoding="utf-8",
            )
            (root / "research").mkdir()
            (root / "validation").mkdir()
            (root / "checks").mkdir()
            (root / "checks/latest.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            kinds = {stage["kind"] for stage in payload["stages"]}
            self.assertIn("research", kinds)
            self.assertIn("validate", kinds)
            self.assertIn("checks/latest.md", payload["checks"])
            self.assertEqual(payload["current_step"], "S1")

    def test_context_write_and_refuse_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 下一步\n\n- Do it\n\n## 研究方法\n",
                encoding="utf-8",
            )
            (root / "research").mkdir()
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["context", tmp, "--write"]), 0)
            content = (root / "CONTEXT.md").read_text(encoding="utf-8")
            self.assertIn("# 阶段契约（草稿）", content)
            self.assertIn("TODO", content)
            self.assertIn("研究", content)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["context", tmp, "--write"]), 1)
                self.assertEqual(main(["context", tmp, "--write", "--force"]), 0)

    def test_context_write_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--write", "--dry-run"]), 0)
            self.assertFalse((root / "CONTEXT.md").exists())
            self.assertIn("# 阶段契约（草稿）", buf.getvalue())

    def test_context_write_has_notes_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["context", tmp, "--write"]), 0)
            content = (root / "CONTEXT.md").read_text(encoding="utf-8")
            self.assertIn("## 说明", content)
            self.assertIn("一次性动作", content)

    def test_context_requires_one_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["context", tmp]), 2)
                self.assertEqual(main(["context", tmp, "--suggest", "--write"]), 2)

    def test_context_script_stage_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n"
                "刷新：`python3 scripts/refresh_data.py`\n\n导出：`python3 scripts/export_report.py`\n",
                encoding="utf-8",
            )
            (root / "scripts").mkdir()
            (root / "scripts/refresh_data.py").write_text("# refresh\n", encoding="utf-8")
            (root / "scripts/export_report.py").write_text("# export\n", encoding="utf-8")
            (root / "checks").mkdir()
            (root / "checks/latest.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · python3 scripts/refresh_data.py --check\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertIn("刷新 / Refresh", names)
            self.assertIn("导出 / Export", names)
            self.assertTrue(any("refresh_data.py --check" in item for item in payload["checks"]))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["context", tmp, "--write"]), 0)
            content = (root / "CONTEXT.md").read_text(encoding="utf-8")
            self.assertIn("刷新 / Refresh", content)
            self.assertIn("导出 / Export", content)

    def test_context_ignores_non_stage_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 运行方式\n\n...\n\n## 最近评审日期\n\n2026-12-13\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertNotIn("运行方式", names)
            self.assertNotIn("最近评审日期", names)

    def test_context_aggregates_test_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests/a.test.mjs").write_text("// test\n", encoding="utf-8")
            (root / "tests/b.test.mjs").write_text("// test\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            validate = [stage for stage in payload["stages"] if stage["kind"] == "validate"]
            self.assertEqual(len(validate), 1)
            self.assertIn("tests/a.test.mjs", validate[0]["sources"])
            self.assertIn("tests/b.test.mjs", validate[0]["sources"])
            self.assertIn("node --test", validate[0]["checks"])

    def test_context_serve_script(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "src/handlers").mkdir(parents=True)
            (root / "src/handlers/serve.mjs").write_text("// serve\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertIn("服务 / Serve", names)

    def test_context_numbered_headings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 1. 研究\n\n## S2 验证\n\n## 阶段 3：发布\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            kinds = {stage["kind"] for stage in payload["stages"]}
            self.assertEqual(kinds, {"research", "validate", "release"})

    def test_context_package_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "scripts": {
                            "collect": "node src/collect.mjs",
                            "start": "node src/serve.mjs",
                            "fast": "node --test 'tests/*.test.mjs'",
                        }
                    }
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertIn("采集 / Collect", names)
            self.assertIn("启动 / Start", names)
            self.assertIn("验证 / Validate", names)
            validate = [stage for stage in payload["stages"] if stage["kind"] == "validate"][0]
            self.assertIn("npm run fast", validate["checks"])

    def test_context_groups_build_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "scripts").mkdir()
            for name in ("build_data.py", "repair_data.py", "split_data.py"):
                (root / "scripts" / name).write_text("# build\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            build = [stage for stage in payload["stages"] if stage["kind"] == "build"]
            self.assertEqual(len(build), 1)
            self.assertEqual(build[0]["name"], "构建 / Build")
            for name in ("scripts/build_data.py", "scripts/repair_data.py", "scripts/split_data.py"):
                self.assertIn(name, build[0]["sources"])

    def test_context_no_pytest_without_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "scripts").mkdir()
            (root / "scripts/test_gate.py").write_text("# test\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            validate = [stage for stage in payload["stages"] if stage["kind"] == "validate"][0]
            self.assertIn("python3 scripts/test_gate.py", validate["checks"])
            self.assertNotIn("pytest", validate["checks"])

    def test_context_pytest_with_tests_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "tests").mkdir()
            (root / "tests/test_gate.py").write_text("# test\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            validate = [stage for stage in payload["stages"] if stage["kind"] == "validate"][0]
            self.assertIn("pytest", validate["checks"])

    def test_context_ignores_recovery_heading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 运行与恢复\n\n...\n",
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertNotIn("运行与恢复", names)

    def test_context_reports_undocumented_external_script(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vault-project"
            root.mkdir()
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n脚本：`mentioned_refresh.py`\n",
                encoding="utf-8",
            )
            ext = Path(tmp) / "external"
            (ext / "scripts").mkdir(parents=True)
            (ext / "scripts/mentioned_refresh.py").write_text("# mentioned\n", encoding="utf-8")
            (ext / "scripts/hidden_refresh.py").write_text("# hidden\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["context", str(root), "--suggest", "--json", "--external", str(ext)]),
                    0,
                )
            payload = json.loads(buf.getvalue())
            self.assertTrue(
                any(item.endswith("scripts/hidden_refresh.py") for item in payload["undocumented_external_scripts"])
            )
            self.assertFalse(
                any(item.endswith("scripts/mentioned_refresh.py") for item in payload["undocumented_external_scripts"])
            )
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main(["context", str(root), "--suggest", "--external", str(ext), "--strict"]),
                    1,
                )
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["context", str(root), "--write", "--external", str(ext)]), 0)
            content = (root / "CONTEXT.md").read_text(encoding="utf-8")
            self.assertIn("未登记的外部脚本", content)
            self.assertIn("hidden_refresh.py", content)

    def test_context_auto_detects_external_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "vault/40-outputs/projects/demo"
            root.mkdir(parents=True)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n工程区：`lui-vault-external/projects/demo/`\n",
                encoding="utf-8",
            )
            ext = base / "lui-vault-external/projects/demo"
            (ext / "scripts").mkdir(parents=True)
            (ext / "scripts/hidden_refresh.py").write_text("# hidden\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", str(root), "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(
                any(item.endswith("scripts/hidden_refresh.py") for item in payload["undocumented_external_scripts"])
            )

    def test_context_external_scan_skips_tests_and_src(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vault-project"
            root.mkdir()
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n工程区：`lui-vault-external/projects/demo/`\n",
                encoding="utf-8",
            )
            ext = Path(tmp) / "lui-vault-external/projects/demo"
            (ext / "scripts").mkdir(parents=True)
            (ext / "src").mkdir()
            (ext / "scripts/hidden_refresh.py").write_text("# hidden\n", encoding="utf-8")
            (ext / "scripts/selftest_hidden.py").write_text("# selftest\n", encoding="utf-8")
            (ext / "scripts/check_gate.py").write_text("# check\n", encoding="utf-8")
            (ext / "src/refresh_module.py").write_text("# module\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", str(root), "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = payload["undocumented_external_scripts"]
            self.assertTrue(any(item.endswith("scripts/hidden_refresh.py") for item in names))
            self.assertTrue(any(item.endswith("scripts/check_gate.py") for item in names))
            self.assertFalse(any("selftest_hidden.py" in item for item in names))
            self.assertFalse(any("src/refresh_module.py" in item for item in names))
            self.assertEqual(payload["undocumented_total"], 2)
            self.assertTrue(any(item.endswith("scripts/check_gate.py") for item in payload["checks"]))

    def test_context_reports_undocumented_total_when_capped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vault-project"
            root.mkdir()
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n工程区：`lui-vault-external/projects/demo/`\n",
                encoding="utf-8",
            )
            ext = Path(tmp) / "lui-vault-external/projects/demo"
            (ext / "scripts").mkdir(parents=True)
            for index in range(15):
                (ext / f"scripts/hidden_refresh_{index:02d}.py").write_text("# hidden\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", str(root), "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["undocumented_total"], 15)
            self.assertEqual(len(payload["undocumented_external_scripts"]), 12)

    def test_context_check_reports_missing_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "vault-project"
            root.mkdir()
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 下一步\n\n- 做 S2\n",
                encoding="utf-8",
            )
            (root / "CONTEXT.md").write_text(
                "- 输入：`README.md`、`src/app.py`、`missing/file.py`、`runs/<run>/plan.json`、`plan.json`、`/sign`\n",
                encoding="utf-8",
            )
            ext = Path(tmp) / "external"
            (ext / "src").mkdir(parents=True)
            (ext / "src/app.py").write_text("# app\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(
                    main(["context", str(root), "--check", "--external", str(ext), "--json"]),
                    1,
                )
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["missing"], ["missing/file.py"])
            (ext / "missing").mkdir()
            (ext / "missing/file.py").write_text("# now exists\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main(["context", str(root), "--check", "--external", str(ext)]),
                    0,
                )

    def test_audit_warns_when_domain_check_predates_context(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 下一步\n\n- 做 S2\n\n[check](checks/latest.md)\n",
                encoding="utf-8",
            )
            (root / "CONTEXT.md").write_text("# Context\n", encoding="utf-8")
            (root / "checks").mkdir()
            (root / "checks/latest.md").write_text(
                "pass\n2020-01-01T00:00:00Z · python3 check.py\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            future = (root / "CONTEXT.md").stat().st_mtime + 10
            os.utime(root / "CONTEXT.md", (future, future))
            report = audit(root)
            self.assertIn("CHECK_STALE", [gap.code for gap in report.gaps])

    def test_record_writes_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main(["record", str(root), "--cmd", "python3 -c 'print(1)'"]),
                    0,
                )
            text = (root / "checks/latest.md").read_text(encoding="utf-8")
            self.assertIn("pass", text.splitlines())
            self.assertIn("cwd:", text)
            self.assertIn("head:", text)
            self.assertIn("dirty:", text)
            self.assertIn("duration_ms:", text)
            self.assertIn("output_sha256:", text)
            self.assertIn("## Output", text)

    def test_record_writes_failure_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main(["record", str(root), "--cmd", "python3 -c 'raise SystemExit(3)'"]),
                    1,
                )
            text = (root / "checks/latest.md").read_text(encoding="utf-8")
            self.assertIn("fail: exit 3", text)

    def test_audit_warns_without_check_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 下一步\n\n- 做 S2\n\n[check](checks/latest.md)\n",
                encoding="utf-8",
            )
            (root / "checks").mkdir()
            (root / "checks/latest.md").write_text(
                "pass\n2026-12-13T00:00:00Z · python3 check.py\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertIn("CHECK_NO_PROVENANCE", [gap.code for gap in report.gaps])

    def test_audit_warns_when_head_changed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True)
            subprocess.run(["git", "config", "user.name", "T"], cwd=root, check=True)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前步骤\n\n- 步骤：S1\n\n## 下一步\n\n- 做 S2\n\n[check](checks/latest.md)\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "README.md"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "one"], cwd=root, check=True)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["record", str(root), "--cmd", "true"]), 0)
            (root / "new.txt").write_text("x\n", encoding="utf-8")
            subprocess.run(["git", "add", "new.txt"], cwd=root, check=True)
            subprocess.run(["git", "commit", "-qm", "two"], cwd=root, check=True)
            report = audit(root)
            self.assertIn("CHECK_HEAD_STALE", [gap.code for gap in report.gaps])

    def test_current_step_skips_table_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前状态\n\n| 项 | 状态 |\n|---|---|\n| 设计 | 完成 |\n\n## 下一步\n\n- 做 M5\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertNotIn("项 | 状态", report.where or "")
            self.assertIn("设计", report.where or "")
            self.assertIn("CURRENT_STEP_TABLE", [gap.code for gap in report.gaps])

    def test_current_step_table_only_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                "# Demo\n\n## 当前状态\n\n| 项 | 状态 |\n|---|---|\n\n## 下一步\n\n- 做 M5\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertIsNone(report.where)
            self.assertIn("NO_CURRENT_STEP", [gap.code for gap in report.gaps])

    def test_context_server_script(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Demo\n\n## 当前步骤\n\n- 步骤：S1\n", encoding="utf-8")
            (root / "src").mkdir()
            (root / "src/server.mjs").write_text("// server\n", encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(main(["context", tmp, "--suggest", "--json"]), 0)
            payload = json.loads(buf.getvalue())
            names = [stage["name"] for stage in payload["stages"]]
            self.assertIn("服务 / Serve", names)

    def test_workspace_md_preferred_over_readme(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# Public package\n\nInstall and usage only.\n", encoding="utf-8")
            (root / "WORKSPACE.md").write_text(
                "# Workspace control\n\n## Current step\n\n- Step: S1\n\n## Next action\n\n- Do it\n\n"
                "[check](checks/latest.md)\n",
                encoding="utf-8",
            )
            (root / "checks").mkdir()
            (root / "checks/latest.md").write_text(
                "---\ntitle: check\n---\npass\n2026-12-13T00:00:00Z · dsw check .\n\n## Failures\n\n- none\n",
                encoding="utf-8",
            )
            report = audit(root)
            self.assertTrue(report.ok, report.to_dict())
            self.assertEqual(report.control_page, "WORKSPACE.md")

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
