"""Exercise shared handoffs from installed clients in isolated sibling checkouts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jarvis import install


ROOT = Path(__file__).resolve().parents[1]


class InstalledWorkspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(home), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                        GIT_ALLOW_PROTOCOL="file")
        self.root = home / "project group"
        self.root.mkdir()
        install(ROOT, self.root, "issue")
        self.web, self.api, self.ops = (self.root / name for name in ("web", "api", "ops"))
        for repo in (self.web, self.api, self.ops):
            repo.mkdir()
            self.git(repo, "init", "-qb", "main")
            self.git(repo, "commit", "--allow-empty", "-qm", "baseline")
            install(ROOT, repo, "issue")
            (repo / "worker.js").write_text(repo.name)
        self.link_workspace()

    def link_workspace(self):
        self.jarvis("workspace", self.root, "--member", "frontend=web",
                    "--member", "backend=api", "--member", "gitops=ops")

    def git(self, repo, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        *args], env=self.env, cwd=repo, check=True, capture_output=True)

    def jarvis(self, *args):
        return subprocess.check_output([sys.executable, "-B", ROOT / "jarvis.py", *args],
                                       env=self.env, cwd=self.root, text=True)

    def memory(self, repo, *args, data=None, client=".agents", reject=False):
        script = repo / client / "skills/jarvis-workflow/scripts/memory.py"
        command = [sys.executable, "-B", script, *args]
        if data is not None:
            # The input path is relative to the caller, even for a shared job.
            (repo / "input.json").write_text(json.dumps(data))
            command.append("input.json")
        result = subprocess.run(command, cwd=repo, env=self.env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2 if reject else 0, result)
        self.assertNotIn("Traceback", result.stderr)
        if not reject:
            return json.loads(result.stdout)


class Workspace(InstalledWorkspace):
    def setUp(self):
        super().setUp()
        self.task = dict(flow="issue", mode="change", goal="fix duplicate notifications",
                         paths=["web/worker.js", "api/worker.js", "ops/worker.js"],
                         work={"F": "web", "B": "api", "G": "gitops"},
                         assignees={"F": "client-dev", "B": "server-dev", "G": "ops-dev"},
                         required={"screen": "F", "request": "B", "manifest": "G"},
                         next="review", handoff="review all three components")

    def report(self, state):
        return dict(agent="reviewer", version=state["version"], checks=[
            dict(id=key, status="pass", evidence="fixture", expected="one", actual="one")
            for key in state["required"]])

    def test_shared_revision_review_and_qa_from_different_roots(self):
        before = set(self.root.rglob("state.sqlite3"))
        preview = self.memory(self.root, "plan", data=self.task)
        self.assertEqual(before, set(self.root.rglob("state.sqlite3")))
        self.assertEqual(self.memory(self.web, "list"), [])
        state = self.memory(self.root, "save", "team", "--rev", "0", data=self.task)
        self.assertEqual(state["adaptive"], preview["adaptive"])
        self.assertEqual(set(state["adaptive"]["repositories"]), {"web", "api", "ops"})
        self.assertTrue(any(key.endswith("/risk/integration") for key in state["required"]))
        self.assertEqual(json.loads(self.jarvis("status", self.api))[0]["job"], "team")
        packet = self.memory(self.ops, "brief", "team", "G", client=".claude")
        self.assertEqual(packet["agent"], "ops-dev")
        self.assertEqual(packet["version"], state["version"])
        self.memory(self.api, "save", "team", "--rev", "0", data=self.task, reject=True)
        self.memory(self.web, "save", "team", "--rev", "1",
                    data=dict(self.task, paths=["worker.js"]), reject=True)
        report = self.report(state)
        self.memory(self.web, "review", "team", "--rev", "1",
                    data=dict(report, agent="server-dev"), reject=True)
        self.memory(self.web, "review", "team", "--rev", "1", data=report, client=".claude")
        self.memory(self.ops, "qa", "team", "--rev", "2", data=report, reject=True)
        self.memory(self.api, "qa", "team", "--rev", "2", data=dict(report, agent="tester"))
        for repo in (self.root, self.api, self.web, self.ops):
            finished = self.memory(repo, "resume", "team")
            self.assertEqual((finished["next"], finished["rev"], finished["stale"]), ("done", 3, False))
            self.assertEqual(finished["version"], state["version"])

    def test_member_relative_paths_and_only_relevant_heads(self):
        task = dict(self.task, paths=["worker.js"], work={"F": "web"},
                    assignees={"F": "client-dev"}, required={"screen": "F"})
        saved = self.memory(self.web, "save", "ui", "--rev", "0", data=task)
        self.assertEqual(saved["paths"], ["web/worker.js"])
        self.assertEqual(saved["adaptive"]["repositories"], ["web"])
        self.git(self.api, "commit", "--allow-empty", "-qm", "unrelated")
        self.assertFalse(self.memory(self.ops, "resume", "ui")["stale"])
        self.git(self.web, "commit", "--allow-empty", "-qm", "new HEAD")
        self.assertTrue(self.memory(self.root, "resume", "ui")["stale"])

    def test_edit_in_another_repository_invalidates_review(self):
        state = self.memory(self.root, "save", "team", "--rev", "0", data=self.task)
        (self.api / "worker.js").write_text("different request")
        self.assertTrue(self.memory(self.web, "brief", "team", "F")["stale"])
        report = self.report(state)
        self.memory(self.ops, "review", "team", "--rev", "1", data=report, reject=True)
        self.assertEqual(self.memory(self.root, "resume", "team")["rev"], 1)

    def test_reassignment_and_recall_reach_the_responsible_member(self):
        state = self.memory(self.root, "save", "team", "--rev", "0", data=self.task)
        report = self.report(state)
        self.memory(self.web, "review", "team", "--rev", "1", data=report)
        report["agent"] = "tester"
        check = next(item for item in report["checks"] if item["id"] == "request")
        check.update(status="fail", cause="implementation", actual="two",
                     lesson="deduplicate requests", regression="retry once")
        result = self.memory(self.ops, "qa", "team", "--rev", "2", data=report)
        self.assertEqual(result["next"], "reassign")
        self.assertEqual(result["decision"]["assignments"][0]["agent"], "server-dev")
        recalled = self.memory(self.api, "recall", "worker.js", client=".claude")
        self.assertEqual(recalled, self.memory(self.root, "recall", "api/worker.js"))
        self.assertEqual([entry["id"] for entry in recalled], ["request"])

    def test_missing_manifest_does_not_fall_back_to_a_full_tree_scan(self):
        manifest = self.root / ".jarvis/workspace.json"
        other = self.root / "other"
        other.mkdir()
        (other / "README.md").write_text("unrelated")
        for first in (True, False):
            if not first:
                self.memory(self.root, "save", "project", "--rev", "0", data=self.task)
            manifest.unlink()
            self.memory(self.root, "list", reject=True)
            scan = subprocess.run([sys.executable, "-B", ".agents/skills/jarvis-workflow/scripts/context.py"],
                                  cwd=self.root, env=self.env, text=True, capture_output=True)
            self.assertEqual(scan.returncode, 2, scan)
            self.assertFalse(scan.stdout)
            self.link_workspace()
        self.assertEqual(self.memory(self.api, "resume", "project")["rev"], 1)

    def test_missing_marker_fails_closed_and_relink_recovers_the_same_job(self):
        state = self.memory(self.root, "save", "team", "--rev", "0", data=self.task)
        marker = self.api / ".jarvis/workspace-member.json"
        original = marker.read_bytes()
        marker.unlink()
        for repo in (self.root, self.api, self.web):
            self.memory(repo, "list", reject=True)
        self.link_workspace()
        self.assertEqual(marker.read_bytes(), original)
        self.assertEqual(self.memory(self.api, "resume", "team")["version"], state["version"])

    def test_unlisted_sibling_remains_independent_and_paths_cannot_escape(self):
        other = self.root / "unlisted"
        other.mkdir()
        self.git(other, "init", "-q")
        install(ROOT, other, "issue")
        (other / "worker.js").write_text("separate")
        (self.web / "link").symlink_to(other, target_is_directory=True)
        for repo, path in ((self.root, "unlisted/worker.js"), (self.web, "../api/worker.js"),
                           (self.root, "web/link/worker.js"), (self.root, "web/.git/HEAD"),
                           (self.api, str(self.web / "worker.js"))):
            with self.subTest(path=path):
                self.memory(repo, "save", "team", "--rev", "0",
                            data=dict(self.task, paths=[path]), reject=True)
        self.memory(self.root, "save", "team", "--rev", "0", data=self.task)
        self.assertEqual(self.memory(other, "list"), [])
        isolated = self.memory(other, "save", "team", "--rev", "0",
                               data=dict(self.task, paths=["worker.js"]))
        self.assertEqual(isolated["paths"], ["worker.js"])
        self.assertEqual(self.memory(self.ops, "resume", "team")["paths"], self.task["paths"])
