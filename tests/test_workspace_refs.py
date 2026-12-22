"""Exercise installed clients against colliding reference IDs in two repositories."""
import json
import subprocess
import sys

if __package__:
    from .test_workspace import InstalledWorkspace
else:
    from test_workspace import InstalledWorkspace


INDEX = "docs/jarvis/standards.json"


class WorkspaceReferences(InstalledWorkspace):
    def setUp(self):
        super().setUp()
        for member in (self.web, self.api):
            (member / ".git/info/exclude").write_text("/docs/\n")
            (member / "docs/jarvis").mkdir(parents=True)
            (member / "docs/product").mkdir()
            (member / "docs/product/rule.md").write_text(member.name)
            (member / "README.md").write_text(member.name)
            policy = dict(kind="feature", status="approved", path="docs/product/rule.md", basis="spec")
            (member / INDEX).write_text(json.dumps({
                "PAGE": dict(policy, kind="screen", scope=["src"], uses=["RULE"]), "RULE": policy}))

    def cli(self, script, *args, member=".", reject=False):
        base = self.root / member
        client = ".agents" if member == "." else ".claude"
        path = base / client / "skills/jarvis-workflow/scripts" / (script + ".py")
        result = subprocess.run([sys.executable, "-B", path, *args], cwd=base, env=self.env,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 2 if reject else 0, result)
        self.assertNotIn("Traceback", result.stderr)
        if not reject:
            return json.loads(result.stdout)

    def test_context_only_scans_members_and_keeps_local_rules(self):
        (self.root / "unrelated").mkdir()
        (self.root / "unrelated/README.md").write_text("unrelated")
        first = self.cli("context")
        self.assertEqual(set(first["standards"]), {"web:PAGE", "web:RULE", "api:PAGE", "api:RULE"})
        self.assertEqual(first["used_by"]["web:RULE"], ["web:PAGE"])
        self.assertEqual(first["sources"]["product-specs"],
                         ["api/docs/product/rule.md", "web/docs/product/rule.md"])
        self.assertNotIn("unrelated/README.md", first["changed"])
        self.assertNotIn("api/README.md", first["sources"].get("api-contracts", []))
        note = {"documentation": dict(version=first["versions"]["documentation"], summary="reviewed")}
        (self.root / "web/input.json").write_text(json.dumps(note))
        self.cli("context", "--notes", "input.json", member="web")
        self.assertEqual(self.cli("context", member="api")["summaries"], {"documentation": "reviewed"})
        (self.root / "api/docs/product/rule.md").write_text("changed")
        refreshed = self.cli("context", member="web")
        self.assertEqual(refreshed["changed"], ["api/docs/product/rule.md"])
        self.assertFalse(refreshed["summaries"])

    def test_cross_client_refs_and_member_scoped_handoff(self):
        preview = self.cli("standards", "web/src/view.js")
        self.assertEqual(preview, self.cli("standards", "src/view.js", member="web"))
        self.assertEqual(set(preview["web/src/view.js"]["standards"]), {"web:PAGE", "web:RULE"})
        task = dict(goal="fix", flow="issue", mode="change", paths=["src/view.js"],
                    work={"F": "ui"}, next="developer", handoff="start", required={"check": "F"})
        saved = self.memory(self.web, "save", "task", "--rev", "0", data=task, client=".claude")
        self.assertEqual(saved["bindings"], {"F": ["web:PAGE", "web:RULE"]})
        self.assertIn("web/" + INDEX, saved["paths"])
        self.assertNotIn("api/" + INDEX, saved["paths"])
        (self.root / "api/" / INDEX).write_text("{}")
        self.assertFalse(self.cli("memory", "resume", "task", member="api")["stale"])
        (self.root / "web/docs/product/rule.md").write_text("changed")
        self.assertTrue(self.cli("memory", "resume", "task")["stale"])

    def test_member_index_cannot_cross_into_another_repo(self):
        index = self.root / "web" / INDEX
        original = json.loads(index.read_text())
        (self.web / "linked").symlink_to(self.api)
        for override in ({"path": "../api/README.md"}, {"scope": ["../api/src"]},
                         {"path": "linked/README.md"}, {"scope": ["linked/src"]},
                         {"uses": ["api:RULE"]}):
            index.write_text(json.dumps(dict(original, PAGE=dict(original["PAGE"], **override))))
            self.cli("standards", "web/src/view.js", reject=True)
            self.assertIn("standards_error", self.cli("context"))
            self.assertEqual(self.cli("standards", "api/src/view.js")["api/src/view.js"]["direct"],
                             ["api:PAGE"])

    def test_shared_job_requires_unambiguous_rules_per_task(self):
        task = dict(goal="shared fix", flow="issue", mode="change", next="developer",
                    paths=["web/src/view.js", "api/src/api.js"], work={"F": "ui", "B": "api"},
                    required={"screen": "F", "service": "B"}, handoff="start")
        self.memory(self.root, "save", "job", "--rev", "0",
                    data=dict(task, bindings={"F": ["PAGE"], "B": ["PAGE"]}), reject=True)
        task["bindings"] = {"F": ["web:PAGE"], "B": ["api:PAGE"]}
        saved = self.memory(self.root, "save", "job", "--rev", "0", data=task)
        for name, owner in (("web", "F"), ("api", "B")):
            self.assertIn(name + "/" + INDEX, saved["paths"])
            self.assertEqual(saved["required"][f"{owner}/ref/{name}:RULE"], owner)
            self.assertEqual(saved["bindings"][owner], [name + ":PAGE", name + ":RULE"])
        self.assertFalse(self.memory(self.ops, "resume", "job")["stale"])
        (self.api / INDEX).write_text("{}")
        self.assertTrue(self.memory(self.web, "resume", "job")["stale"])
