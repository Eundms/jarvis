import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from jarvis import install

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name) / "project"
        self.project.mkdir()
        self.config = self.project / ".jarvis/config.json"

    def run_cli(self, *args, reject=False):
        result = subprocess.run([ROOT / "jarvis", *args], cwd=self.project,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, not reject, result)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr if reject else result.stdout

    def test_partial_install_and_tracker_validation(self):
        self.run_cli("init", "--flow", "feature")
        self.assertEqual(json.loads(self.config.read_text()), {"tracker": "local"})
        self.assertFalse((self.project / ".jarvis/jira.json").exists())
        self.assertEqual(self.run_cli("list").count("jarvis-feature-workflow"), 2)
        for data in [{"tracker": "jira"}, {"tracker": "github", "repository": "wrong"}, {}]:
            self.config.write_text(json.dumps(data))
            self.run_cli("doctor", reject=True)
        for data in [{"tracker": "github", "repository": "team/app"},
                     json.loads((ROOT / "examples/vvue.json").read_text())]:
            self.config.write_text(json.dumps(data))
            self.run_cli("update")
            self.assertEqual(json.loads(self.config.read_text()), data)
            self.assertIn(data["tracker"], self.run_cli("doctor"))
        self.assertNotIn("jarvis-issue-workflow", self.run_cli("list"))
        self.run_cli("init", "--flow", "issue")
        self.assertEqual(self.run_cli("list").count("jarvis-issue-workflow"), 2)
        self.run_cli("update", "--flow", "infra", reject=True)

    def test_update_preflight_and_repair(self):
        source = self.project.parent / "source"
        for folder in ("shared", "flows"):
            shutil.copytree(ROOT / folder, source / folder)
        install(source, self.project)
        name = Path("skills/jarvis-workflow/SKILL.md")
        first = self.project / ".agents" / name
        second = self.project / ".claude" / name
        original = first.read_bytes()
        (source / "shared" / name).write_text("updated")
        second.write_text("local")
        with self.assertRaises(ValueError):
            install(source, self.project, update=True)
        self.assertEqual(first.read_bytes(), original)
        self.assertEqual(second.read_text(), "local")
        self.run_cli("doctor", reject=True)
        second.unlink()
        install(source, self.project, update=True)
        self.assertEqual(first.read_text(), "updated")
        self.assertEqual(second.read_text(), "updated")
        install(source, self.project, update=True)

    def test_symlink_refused_before_writes(self):
        (self.project / ".jarvis").symlink_to(self.project.parent)
        self.run_cli("init", reject=True)
        self.assertFalse((self.project / ".agents").exists())
        self.assertFalse((self.project.parent / "config.json").exists())
