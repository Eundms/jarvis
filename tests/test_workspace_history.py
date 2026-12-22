"""Original checkout databases must remain usable without being merged or overwritten."""
import json
import subprocess
import sys

if __package__:
    from .test_workspace import InstalledWorkspace
else:
    from test_workspace import InstalledWorkspace


class History(InstalledWorkspace):
    def link_workspace(self):
        # Generate two real, independent jobs before enabling sharing.
        self.saved = {}
        for repo in (self.web, self.api):
            state = self.memory(repo, "save", "same", "--rev", "0", data=dict(
                flow="issue", mode="change", goal="baseline", paths=["worker.js"],
                work={"F": "web"}, next="developer", handoff="legacy handoff"))
            self.saved[repo] = (state, (repo / ".git/jarvis/state.sqlite3").read_bytes())
        super().link_workspace()

    def test_qualified_names_and_original_versions(self):
        self.assertEqual({s["job"] for s in self.memory(self.root, "list")}, {"web:same", "api:same"})
        self.memory(self.web, "resume", "same", reject=True)
        self.memory(self.root, "save", "web:same", "--rev", "0", data={}, reject=True)
        for folder, (old, raw) in self.saved.items():
            job = folder.name + ":same"
            state = self.memory(self.ops, "resume", job)
            self.assertEqual(state["paths"], [folder.name + "/worker.js"])
            self.assertTrue(state["legacy"])
            self.assertFalse(state["stale"])
            self.assertEqual(state["version"], old["version"])
            (folder / "worker.js").write_text("changed")
            self.assertTrue(self.memory(self.root, "resume", job)["stale"])
            self.assertEqual((folder / ".git/jarvis/state.sqlite3").read_bytes(), raw)

    def test_release_and_deployment_share_the_same_gate(self):
        candidate = dict(product_version="2.0.0", rc="2.0.0-rc.1", components={
            "web": dict(commit="a" * 40, artifact="sha256:" + "b" * 64)})
        task = dict(flow="release", mode="verify", goal="review release", work={"R":"release"},
                    next="qa", handoff="candidate", assignees={"R":"manager"},
                    paths=["web/worker.js", "ops/worker.js"], candidate=candidate)
        state = self.memory(self.root, "save", "rel", "--rev", "0", data=task)
        checks = [dict(id=key, status="pass", evidence="fixture", expected=candidate["rc"],
                       actual=candidate["rc"]) for key in state["required"]]
        next(c for c in checks if c["id"] == "R/candidate")["candidate"] = candidate
        self.memory(self.web, "qa", "rel", "--rev", "1", data=dict(
            agent="qa", version=state["version"], checks=checks))

        def deploy(cwd, *args):
            command = [sys.executable, "-B", ".claude/skills/jarvis-workflow/scripts/deployment.py"]
            return json.loads(subprocess.check_output(command + list(args), cwd=cwd, env=self.env))

        inputs = dict(version=state["version"], environments=[
            dict(name="stage", previous="none", health="ok", stop="error", recovery="remove")])
        (self.ops / "input.json").write_text(json.dumps(inputs))
        deploy(self.ops, "plan", "rel", "input.json")
        self.assertFalse(deploy(self.api, "status", "rel")["stale"])
        (self.web / "worker.js").write_text("updated")
        self.assertTrue(deploy(self.root, "status", "rel")["stale"])
