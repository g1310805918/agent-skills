"""Run the distributed skill against disposable, local Git repositories."""

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None
try:
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None

SKILL = Path(__file__).resolve().parents[1] / "clearance-code-review"


class PackageTest(unittest.TestCase):
    @unittest.skipUnless(yaml, "requires PyYAML")
    def test_metadata(self):
        _, header, body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(header)
        self.assertEqual(meta["name"], SKILL.name)
        self.assertTrue(meta["description"].strip() and body.strip())

    @unittest.skipUnless(yaml, "requires PyYAML")
    def test_codex_requires_explicit_invocation(self):
        config = yaml.safe_load((SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8"))
        self.assertIs(config["policy"]["allow_implicit_invocation"], False)

    def test_local_references_resolve_within_skill(self):
        for doc in SKILL.rglob("*.md"):
            for link in re.findall(r"\]\(([^)#]+)", doc.read_text(encoding="utf-8")):
                if "://" not in link:
                    target = (doc.parent / link).resolve()
                    self.assertTrue(target.is_file() and target.is_relative_to(SKILL), target)

    def test_rule_ids_unique(self):
        seen = set()
        for doc in (SKILL / "rules").glob("*.md"):
            for line in doc.read_text(encoding="utf-8").splitlines():
                if line.startswith("- "):
                    key, level, description = line[2:].split(" | ", 2)
                    self.assertNotIn(key, seen)
                    self.assertIn(level, ("严重", "警告", "提示"))
                    self.assertTrue(description)
                    seen.add(key)
        self.assertTrue(seen)


class ReviewTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.repo = self.work / "target repo"
        self.repo.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        LC_ALL="C", GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid")
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            self.env.pop(key, None)
        self.git("init", "-q", "-b", "main")
        self.commit("base", "App.java")
        self.git("tag", "v1")
        self.git("switch", "-qc", "申报/feature/demo")
        self.commit("feature", "App.java", "src/test/java/T.java", "mod/src/test/resources/test.xml")
        self.git("tag", "-a", "v2", "-m", "release")
        self.git("switch", "-q", "main")
        self.commit("parallel", "other.txt")
        self.git("switch", "-q", "申报/feature/demo")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def commit(self, message, *files):
        for filename in files:
            file = self.repo / filename
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(message + "\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def script(self, name, *args, success=True, no_packages=False):
        flags = ["-S"] if no_packages else []
        result = subprocess.run([sys.executable, *flags, SKILL / "scripts" / name, *args],
                                cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def scope(self, *args):
        return json.loads(self.script("scope.py", *args).stdout)

    def test_diverged_branch_and_test_paths(self):
        scope = self.scope()
        self.assertEqual(scope["base_ref"], "refs/heads/main")
        self.assertEqual(scope["left"], self.git("rev-parse", "v1"))
        self.assertEqual(scope["stat"], "1 file changed, 1 insertion(+), 1 deletion(-)")
        self.assertIn("3 files changed", self.scope("--include-tests")["stat"])
        self.assertIn("2 files changed", self.scope("--two-dot")["stat"])
        self.git("branch", "master", "v1")
        self.assertEqual(self.scope()["base_ref"], "refs/heads/master")

    def test_tag_snapshot_ignores_head_and_worktree(self):
        self.commit("later", "App.java")
        (self.repo / "App.java").write_text("uncommitted")
        before = self.git("status", "--porcelain")
        scope = self.scope("v1", "v2")
        self.assertEqual(scope["target"], self.git("rev-parse", "v2^{commit}"))
        self.assertIn("feature", self.git("blame", scope["target"], "--", "App.java"))
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual((self.repo / "App.java").read_text(), "uncommitted")

    def test_tag_rollback_and_explicit_comparison(self):
        self.git("tag", "parallel", "main")
        self.assertIn("2 files changed", self.scope("parallel", "v2")["stat"])
        self.assertIn("1 file changed", self.scope("--three-dot", "parallel", "v2")["stat"])
        self.assertIn("1 deletion", self.scope("v2", "v1")["stat"])

    def test_exact_names_and_namespace_precedence(self):
        self.git("branch", "v1", "main")
        self.assertEqual(self.scope("v1")["base_ref"], "refs/heads/v1")
        self.assertEqual(self.scope("refs/tags/v1")["base_ref"], "refs/tags/v1")
        self.assertEqual(self.scope("v1", "v2")["base_ref"], "refs/tags/v1")
        self.assertEqual(self.scope("--allow-branches", "main", "v2")["base_ref"], "refs/heads/main")
        for args in [("main", "v2"), ("unknown",), ("main~1",), ("v1", "v2", "v3")]:
            with self.subTest(args=args):
                self.script("scope.py", *args, success=False)
        self.assertFalse((self.repo / "code-review").exists())

    def test_detached_head_and_no_default_branch(self):
        self.git("switch", "--detach", "-q")
        self.assertTrue(self.scope()["label"].startswith("HEAD-"))
        self.git("branch", "-m", "main", "elsewhere")
        self.script("scope.py", success=False)

    def test_remote_ref_and_non_commit_tag(self):
        self.git("update-ref", "refs/remotes/origin/main", self.git("rev-parse", "main"))
        self.assertEqual(self.scope("origin/main")["base_ref"], "refs/remotes/origin/main")
        self.git("tag", "tree-only", "HEAD^{tree}")
        self.script("scope.py", "v1", "tree-only", success=False)

    def prepare_report(self, levels):
        (self.work / "scope.json").write_text(json.dumps(self.scope()), encoding="utf-8")
        draft = "## 二\n{{BLOCKERS}}\n## 四\n{{FINDINGS}}\n## 六\n{{SUMMARY}}\n"
        (self.work / "report.md").write_text(draft, encoding="utf-8")
        issues = [dict(level=level, dimension="规范", title="=1+1", file="App.java",
                       location=f"行 {i}", module="根目录", author="Test", commit="abc (Test)",
                       rule="工程改进", evidence="a | b\n<x>", fix="复核") for i, level in enumerate(levels, 1)]
        (self.work / "issues.json").write_text(json.dumps(issues), encoding="utf-8")

    @unittest.skipUnless(load_workbook, "requires openpyxl")
    def test_matching_issue_ids_and_status_validation(self):
        self.prepare_report(["提示", "警告", "待定", "阻断"])
        md, excel = map(Path, self.script("report.py", self.work).stdout.splitlines())
        report = md.read_text(encoding="utf-8")
        self.assertIn("不通过（阻断 1，警告 1，提示 2）", report)
        self.assertIn("a &#124; b<br>&lt;x&gt;", report)
        self.assertEqual(md.stem, excel.stem)
        self.assertEqual(md.stem, "code-review-申报-feature-demo-V1")
        book = load_workbook(excel)
        self.addCleanup(book.close)
        self.assertEqual(book.sheetnames, ["问题清单"])
        sheet = book.active
        self.assertEqual(sheet.freeze_panes, "B2")
        self.assertEqual(sheet.auto_filter.ref, "A1:J5")
        self.assertEqual(sheet.max_column, 10)
        self.assertEqual(re.findall(r"ISSUE-\d+", report), [c.value for c in sheet["A"][1:]])
        self.assertEqual(sheet["B2"].value, "高危（HIGH）")
        self.assertEqual(sheet["F2"].value, "行 4")
        self.assertEqual(sheet["D2"].data_type, "s")
        self.assertEqual(sheet["D2"].value, "=1+1")
        self.assertTrue(all(c.value == "待反馈" for c in sheet["I"][1:]))
        validation, = sheet.data_validations.dataValidation
        self.assertEqual(str(validation.sqref), "I2:I5")
        self.assertEqual(validation.formula1, '"待反馈,已修复,接受风险,误报"')

    @unittest.skipUnless(load_workbook, "requires openpyxl")
    def test_empty_issues_and_unpaired_versions(self):
        self.prepare_report([])
        md, excel = map(Path, self.script("report.py", self.work).stdout.splitlines())
        book = load_workbook(excel)
        self.addCleanup(book.close)
        self.assertEqual(book.active.max_row, 1)
        self.assertIn("通过（阻断 0，警告 0，提示 0）", md.read_text(encoding="utf-8"))
        old = excel.with_name(excel.name.replace("V1.", "V9."))
        old.write_bytes(b"keep")
        md2, excel2 = map(Path, self.script("report.py", self.work).stdout.splitlines())
        self.assertTrue(md2.stem.endswith("-V10") and md2.stem == excel2.stem)
        self.assertEqual(old.read_bytes(), b"keep")

    def test_missing_excel_dependency(self):
        self.prepare_report(["警告"])
        result = self.script("report.py", self.work, no_packages=True, success=False)
        self.assertIn("Excel 未生成", result.stderr)
        md = Path(result.stdout.strip())
        self.assertIn("有条件通过", md.read_text(encoding="utf-8"))
        self.assertFalse(md.with_suffix(".xlsx").exists())

    def test_invalid_input_does_not_publish(self):
        self.prepare_report(["未核实"])
        self.script("report.py", self.work, success=False)
        self.prepare_report([])
        (self.work / "report.md").write_text("incomplete")
        self.script("report.py", self.work, success=False)
        self.assertFalse((self.repo / "code-review").exists())

    def test_output_cannot_escape_repository(self):
        self.prepare_report([])
        output = self.work / "outside"
        output.mkdir()
        (self.repo / "code-review").symlink_to(output, target_is_directory=True)
        self.script("report.py", self.work, success=False)
        self.assertFalse(list(output.iterdir()))

    @unittest.skipUnless(load_workbook, "requires openpyxl")
    def test_documented_example(self):
        self.prepare_report([])
        guide = (SKILL / "references" / "report.md").read_text(encoding="utf-8")
        for lang, name in (("json", "issues.json"), ("markdown", "report.md")):
            body = guide.split("```" + lang + "\n", 1)[1].split("```", 1)[0]
            (self.work / name).write_text(body, encoding="utf-8")
        md, excel = map(Path, self.script("report.py", self.work).stdout.splitlines())
        report = md.read_text(encoding="utf-8")
        book = load_workbook(excel)
        self.addCleanup(book.close)
        self.assertIn(book.active["D2"].value, report)
        self.assertIn("有条件通过", report)
        self.assertNotIn("🔴", report)
