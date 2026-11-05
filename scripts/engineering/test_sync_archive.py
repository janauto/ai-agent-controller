#!/usr/bin/env python3
"""Offline behavioral checks; all writes are confined to temporary repositories."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("sync_archive.py").resolve()


class ArchiveChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="engineering-archive-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.repo = Path(self.temp.name) / "archive"
        self.root.mkdir()
        self.repo.mkdir()
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Archive Test")
        self.git("config", "user.email", "archive-test@example.invalid")
        self.git("remote", "add", "origin", "https://github.com/janauto/-.git")
        self.put("AGENTS.md", "# Project\n[docs](docs/engineering/README.md)\n")
        self.put(".agents/skills/hardware-ai-engineering/SKILL.md", "---\nname: test\ndescription: test\n---\n")
        self.put("docs/engineering/README.md", "# Engineering\n[source](../../AGENTS.md)\n[local](../../private.step)\n")
        self.put("docs/engineering/07-持续更新与同步规则.md", "# Rules\n")
        self.put("docs/engineering/03-踩坑库.md", "# Cases\n")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True).stdout.strip()

    def put(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_export(self, apply=False, expected=0):
        command = [sys.executable, str(SCRIPT), "--project-root", str(self.root), "--archive", str(self.repo)]
        if apply:
            command.append("--apply")
        result = subprocess.run(command, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, expected, result.stderr)
        return json.loads(result.stdout) if expected == 0 else result.stderr

    def commit(self):
        self.git("add", "--", ".")
        self.git("commit", "-m", "test snapshot")

    def test_scope_links_and_repeat(self):
        self.put("private.step", "NOT FOR ARCHIVE")
        self.put(".env", "NOT FOR ARCHIVE")
        before = self.run_export()
        self.assertTrue(before["changed_files"])
        self.assertFalse((self.repo / "projects").exists())
        self.run_export(apply=True)
        base = self.repo / "projects/ai-controller"
        self.assertFalse((base / "private.step").exists())
        self.assertFalse((base / ".env").exists())
        self.assertFalse((base / "AGENTS.md").exists())
        text = (base / "docs/engineering/README.md").read_text()
        self.assertIn("../../PROJECT-AGENTS.md", text)
        self.assertIn("本地资料，未纳入此备份", text)
        self.commit()
        self.assertEqual(self.run_export()["changed_files"], [])

    def test_source_deletion_retains_archive(self):
        source = self.put("docs/engineering/old.md", "# Old case\n")
        self.run_export(apply=True)
        self.commit()
        source.unlink()
        self.run_export(apply=True)
        target = "projects/ai-controller/docs/engineering/old.md"
        manifest = json.loads((self.repo / "projects/ai-controller/archive-manifest.json").read_text())
        self.assertEqual((self.repo / target).read_text(), "# Old case\n")
        self.assertTrue(manifest["files"][target]["retained_missing_source"])

    def test_markdown_eof_normalized_without_changing_source(self):
        original = "# Reference\nHard break  \nNext line\n\n\n"
        source = self.put("docs/engineering/reference.md", original)
        self.run_export(apply=True)
        target = self.repo / "projects/ai-controller/docs/engineering/reference.md"
        self.assertEqual(source.read_text(), original)
        self.assertEqual(target.read_text(), "# Reference\nHard break  \nNext line\n")
        self.commit()
        self.assertEqual(self.run_export()["changed_files"], [])

    def test_detects_archive_edits(self):
        self.run_export(apply=True)
        self.commit()
        (self.repo / "projects/ai-controller/PROJECT-AGENTS.md").write_text("Manual archive change")
        self.assertIn("changed outside exporter", self.run_export(apply=True, expected=1))

    def test_credential_is_not_written_or_printed(self):
        token = "gh" + "p_" + "A" * 36
        self.put("docs/engineering/secret.md", token)
        error = self.run_export(apply=True, expected=1)
        self.assertIn("Possible credential", error)
        self.assertNotIn(token, error)
        self.assertFalse((self.repo / "projects").exists())

    def test_symlink_is_not_followed(self):
        secret = Path(self.temp.name) / "outside.txt"
        secret.write_text("outside source")
        (self.root / "docs/engineering/link.md").symlink_to(secret)
        self.assertIn("Symlink refused", self.run_export(apply=True, expected=1))

    def test_wrong_remote_and_dirty_checkout_stop(self):
        self.git("remote", "set-url", "origin", "https://github.com/example/other.git")
        self.assertIn("Unexpected archive origin", self.run_export(apply=True, expected=1))
        self.git("remote", "set-url", "origin", "https://github.com/janauto/-.git")
        unrelated = self.repo / "unrelated.txt"
        unrelated.write_text("keep")
        self.assertIn("uncommitted files", self.run_export(apply=True, expected=1))
        self.assertEqual(unrelated.read_text(), "keep")


if __name__ == "__main__":
    unittest.main(verbosity=2)
