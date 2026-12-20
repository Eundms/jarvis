"""Use installed skills in separate processes, as on a session restart."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jarvis import install


class WorkflowStateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        install(Path(__file__).resolve().parents[1], self.root, "issue")
        self.file = self.root / "worker.js"
        self.file.write_text("first")
        self.handoff = {"flow": "issue", "goal": "notification", "mode": "change",
                        "paths": ["worker.js"], "developers": ["dev"], "required": {"A": "FE"},
                        "handoff": "review the worker", "next": "review"}

    def cli(self, *args, script="memory", data=None, agent=".agents", reject=False):
        path = self.root / agent / "skills/jarvis-workflow/scripts" / (script + ".py")
        command = [sys.executable, "-B", path, *args]
        if data is not None:
            payload = self.root / "input.json"
            payload.write_text(json.dumps(data))
            command.append(payload)
        result = subprocess.run(command, cwd=self.root, text=True, capture_output=True)
        if reject:
            self.assertEqual(result.returncode, 2, result)
            self.assertNotIn("Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def submit(self, action, rev, data, **options):
        return self.cli(action, "job", "--rev", str(rev), data=data, **options)

    def report(self, state, agent, fail=False):
        check = {"id": "A", "status": "pass", "expected": "target", "actual": "target",
                 "evidence": "worker.js:7"}
        if fail:
            check.update(status="fail", cause="implementation", actual="other",
                         lesson="compare query", regression="test two dates")
        return {"version": state["version"], "agent": agent, "checks": [check]}

    def test_review_reassignment_resume_and_recall(self):
        saved = self.submit("save", 0, self.handoff)
        self.submit("qa", 1, self.report(saved, "qa"), reject=True)
        self.submit("review", 1, self.report(saved, "dev"), reject=True)
        failed = self.submit("review", 1, self.report(saved, "reviewer", fail=True))
        self.assertEqual(failed["next"], "reassign")
        self.assertEqual(failed["decision"]["assignments"][0]["task"], "FE")
        resumed = self.cli("resume", "job", agent=".claude")
        self.assertFalse(resumed["stale"])
        self.assertEqual(resumed["attempt"], 2)
        self.submit("save", 1, self.handoff, reject=True)
        self.file.write_text("fixed")
        self.assertTrue(self.cli("resume", "job")["stale"])
        fixed = self.submit("save", 2, self.handoff)
        self.submit("review", 3, self.report(saved, "reviewer"), reject=True)
        approved = self.submit("review", 3, self.report(fixed, "reviewer"))
        self.assertEqual(approved["next"], "qa")
        self.submit("qa", 4, self.report(fixed, "reviewer"), reject=True)
        done = self.submit("qa", 4, self.report(fixed, "qa"))
        self.assertEqual(done["next"], "done")
        self.assertEqual(self.cli("recall", "worker.js")[0]["regression"], "test two dates")
        self.assertEqual(self.cli("recall", "other.js"), [])
        self.submit("save", 5, self.handoff, reject=True)

    def test_changed_input_invalidates_review_and_qa_failure_reopens_review(self):
        state = self.submit("save", 0, self.handoff)
        self.submit("review", 1, self.report(state, "r"))
        self.file.unlink()
        self.submit("qa", 2, self.report(state, "qa"), reject=True)
        self.file.write_text("first")
        failed = self.submit("qa", 2, self.report(state, "qa", fail=True))
        self.assertEqual(failed["next"], "reassign")
        self.assertEqual(self.cli("recall", "worker.js")[0]["stage"], "qa")
        self.submit("save", 3, dict(self.handoff, next="qa"), reject=True)
        self.submit("save", 3, dict(self.handoff, required={"B": "BE"}), reject=True)

    def test_read_only_verification_cannot_gain_write_access(self):
        task = dict(self.handoff, mode="verify", next="qa", developers=[])
        state = self.submit("save", 0, task)
        self.submit("save", 1, self.handoff, reject=True)
        failed = self.submit("qa", 1, self.report(state, "qa", fail=True))
        self.assertEqual(failed["next"], "reported")
        self.assertFalse(failed["decision"]["assignments"])

    def test_specialists_persist_across_clients_and_failed_review(self):
        task = dict(self.handoff, flow="feature", work={"W1": "ui", "W2": "query", "W3": "migration"},
                    assignees={"W1": "web-1", "W2": "api-1", "W3": "data-1"},
                    required={"A": "W2"}, signals=["access", "database", "access"])
        state = self.submit("save", 0, task)
        self.assertEqual(state["owners"], {"W1": "frontend", "W2": "backend", "W3": "dba"})
        self.assertEqual(state["team"], {"lead": "planner", "advisors": ["security", "ux"]})
        self.submit("review", 1, self.report(state, "data-1"), reject=True)
        failed = self.submit("review", 1, self.report(state, "reviewer", fail=True), agent=".claude")
        self.assertEqual(failed["decision"]["assignments"],
                         [{"task": "W2", "role": "backend", "agent": "api-1", "ids": ["A"]}])
        self.submit("save", 2, dict(task, required={"A": "W3"}), reject=True)
        self.submit("save", 2, dict(task, work={"W2": "web"}), reject=True)
        self.submit("save", 2, dict(task, work=None), reject=True)
        self.file.write_text("fixed")
        del task["work"], task["signals"]
        task["assignees"] = {"W2": "api-2"}
        saved = self.submit("save", 2, task)
        self.assertEqual(saved["owners"], state["owners"])
        self.assertEqual(saved["team"], state["team"])
        self.assertEqual(saved["assignees"]["W1"], "web-1")
        self.submit("review", 3, self.report(saved, "api-1"), reject=True)
        reviewed = self.submit("review", 3, self.report(saved, "r"))
        failed = self.submit("qa", 4, self.report(reviewed, "qa", fail=True))
        self.assertEqual(failed["decision"]["assignments"][0]["role"], "backend")
        self.assertEqual(failed["decision"]["assignments"][0]["agent"], "api-2")

    def test_readme_creation_and_stale_instructions_in_both_clients(self):
        install(Path(__file__).resolve().parents[1], self.root, "docs")
        task = dict(self.handoff, flow="docs", goal="Document the worker", next="document",
                    work={"D": "readme"}, required={"A": "D"}, developers=[],
                    paths=["README.md", "worker.js"], handoff="Prepare a quick start")
        state = self.submit("save", 0, task)
        self.assertEqual(state["team"], {"lead": "documentation", "advisors": []})
        self.assertEqual(state["owners"], {"D": "documentation"})
        (self.root / "README.md").write_text("# Quick start")
        self.assertTrue(self.cli("resume", "job", agent=".claude")["stale"])
        state = self.submit("save", 1, dict(task, next="review", assignees={"D": "writer"}))
        self.submit("review", 2, self.report(state, "writer"), reject=True)
        self.submit("review", 2, self.report(state, "reviewer"), agent=".claude")
        self.submit("qa", 3, self.report(state, "writer"), reject=True)
        self.file.write_text("new usage")
        self.submit("qa", 3, self.report(state, "qa"), reject=True)
        self.assertTrue(self.cli("resume", "job")["stale"])

    def test_mixed_job_returns_failed_docs_only_to_original_writer(self):
        task = dict(self.handoff, work={"FE": "web"}, signals=["usage"], next="consult")
        advised = self.submit("save", 0, task)
        self.assertEqual(advised["team"]["advisors"], ["documentation"])
        self.assertEqual(advised["owners"], {"FE": "frontend"})
        task.update(next="document", work={"FE": "web", "D": "readme"},
                    paths=["worker.js", "README.md"])
        writing = self.submit("save", 1, task)
        self.assertFalse(writing["team"]["advisors"])
        (self.root / "README.md").write_text("node old.js")
        task.update(next="review", assignees={"FE": "dev", "D": "writer"})
        self.submit("save", 2, task, reject=True)  # Product checks alone cannot cover docs.
        task["required"]["USAGE"] = "D"
        state = self.submit("save", 2, task)
        report = self.report(state, "reviewer")
        report["checks"].append({"id": "USAGE", "status": "pass", "expected": "worker",
                                 "actual": "worker", "evidence": "README.md"})
        self.submit("review", 3, report)
        report.update(agent="qa")
        report["checks"][1].update(status="fail", actual="old.js", cause="implementation",
                                   lesson="Use worker.js", regression="Check the quick start")
        failed = self.submit("qa", 4, report, agent=".claude")
        self.assertEqual(failed["decision"]["assignments"], [
            {"task": "D", "role": "documentation", "agent": "writer", "ids": ["USAGE"]}])
        (self.root / "README.md").write_text("node worker.js")
        fixed = self.submit("save", 5, task)
        report.update(version=fixed["version"], agent="reviewer")
        report["checks"][1] = {"id": "USAGE", "status": "pass", "expected": "worker.js",
                               "actual": "worker.js", "evidence": "README.md"}
        self.submit("review", 6, report)
        self.assertEqual(self.submit("qa", 7, dict(report, agent="qa"))["next"], "done")
        resumed = self.cli("resume", "job", agent=".claude")
        self.assertEqual(resumed["verified"]["USAGE"], "README.md")
        self.assertFalse(resumed["findings"])

    def test_docs_review_only_cannot_start_writing_or_change_code(self):
        self.submit("save", 0, dict(self.handoff, next="document"), reject=True)
        task = dict(self.handoff, flow="docs", mode="verify", work={"FE": "readme"},
                    paths=["README.md", "worker.js"], developers=[], next="qa")
        self.submit("save", 0, dict(task, work={"FE": "api"}), reject=True)
        self.submit("save", 0, dict(task, next="document"), reject=True)
        self.submit("save", 0, dict(task, mode="change", next="developer"), reject=True)
        state = self.submit("save", 0, task)
        result = self.submit("qa", 1, self.report(state, "qa", fail=True))
        self.assertEqual(result["next"], "reported")
        self.assertFalse(result["decision"]["assignments"])

    def test_docs_partial_install_and_discovery(self):
        project = self.root / "standalone"
        project.mkdir()
        install(Path(__file__).resolve().parents[1], project, "docs")
        for client in (".agents", ".claude"):
            skills = project / client / "skills"
            self.assertFalse((skills / "jarvis-feature-workflow").exists())
            for step in ("docs-workflow", "readme", "review", "verify", "memory", "workflow"):
                self.assertTrue((skills / f"jarvis-{step}" / "SKILL.md").is_file())
            self.assertTrue((self.root / client / "skills/jarvis-readme/SKILL.md").is_file())
        for name in ("README", "packages/api/README.ko.md", "docs/setup.rst", "docs/secret.md"):
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text("guide")
        scan = self.cli(script="context")
        self.assertEqual(scan["sources"]["documentation"],
                         ["README", "docs/setup.rst", "packages/api/README.ko.md"])

    def test_query_calls_dba_but_an_unrelated_request_does_not(self):
        task = dict(self.handoff, next="consult", work={"FE": "query"})
        state = self.submit("save", 0, task)
        self.assertEqual(state["owners"], {"FE": "backend"})
        self.assertEqual(state["team"], {"lead": "qa", "advisors": ["dba"]})
        state = self.cli("save", "separate", "--rev", "0", data=dict(task, work={"FE": "web"}))
        self.assertEqual(state["owners"], {"FE": "frontend"})
        self.assertEqual(state["team"]["advisors"], [])

    def test_bad_assignment_cannot_fall_back_to_generic_developer(self):
        for invalid in ({"work": {}}, {"work": {"other": "api"}}, {"work": {"FE": "qa"}},
                        {"work": {"FE": "db-health"}}, {"work": {"FE": "web"}, "signals": ["bad"]},
                        {"work": {"FE": "api"}, "owners": {"FE": "frontend"}},
                        {"work": {"FE": "api"}, "assignees": {"unknown": "dev"}}):
            with self.subTest(invalid=invalid):
                self.submit("save", 0, dict(self.handoff, **invalid), reject=True)

    def test_ops_diagnosis_requires_independent_qa_and_never_opens_a_fix(self):
        install(Path(__file__).resolve().parents[1], self.root, "sre")
        task = dict(self.handoff, flow="sre", mode="verify", next="diagnose",
                    work={"OBS": "health"}, developers=[], required={"A": "OBS"})
        self.submit("save", 0, dict(task, mode="change", work={"OBS": "api"}), reject=True)
        self.submit("save", 0, dict(task, next="developer"), reject=True)
        self.submit("save", 0, dict(task, next="qa"), reject=True)
        self.assertEqual(self.submit("save", 0, task)["team"], {"lead": "sre", "advisors": []})
        task.update(next="consult", work={"OBS": "health", "B": "db-health"},
                    signals=["database", "application"], analysts=["ops"])
        consulted = self.submit("save", 1, task)
        self.assertEqual(consulted["owners"], {"OBS": "sre", "B": "dba"})
        self.assertEqual(consulted["team"]["advisors"], ["backend"])
        saved = self.submit("save", 2, dict(task, next="qa", analysts=["db", "app"]))
        for analyst in ("ops", "db", "app"):
            self.submit("qa", 3, self.report(saved, analyst), reject=True)
        done = self.submit("qa", 3, self.report(saved, "qa", fail=True))
        self.assertEqual(done["next"], "reported")
        self.assertFalse(done["decision"]["assignments"])
        self.assertEqual(self.cli("resume", "job", agent=".claude")["next"], "reported")

    def test_standalone_sre_install_includes_all_roles_and_steps_in_both_clients(self):
        project = self.root / "ops"
        project.mkdir()
        source = Path(__file__).resolve().parents[1]
        install(source, project, "sre")
        install(source, project, "sre")
        for client in (".agents", ".claude"):
            skills = project / client / "skills"
            self.assertFalse((skills / "jarvis-issue-workflow").exists())
            for stage in ("sre-workflow", "sre-triage", "sre-diagnose", "sre-report",
                          "db-health", "db-change", "db-query", "verify", "memory"):
                self.assertTrue((skills / f"jarvis-{stage}" / "SKILL.md").is_file())
            scripts = skills / "jarvis-workflow/scripts"
            result = subprocess.run([sys.executable, "-B", "-c",
                                     "import team, json; print(json.dumps(sorted("
                                     "set(team.LEADS.values()) | set(team.SIGNALS.values()) | "
                                     "{r for roles in team.DOMAINS.values() for r in roles})))"],
                                    cwd=scripts, check=True, text=True, capture_output=True)
            for role in json.loads(result.stdout):
                self.assertTrue((scripts.parent / "references" / f"{role}.md").is_file())

    def test_ops_close_retains_summary_and_scoped_evidence_without_raw_observations(self):
        task = dict(self.handoff, flow="sre", mode="verify", next="qa", developers=[],
                    handoff="Elevated waits. Recovery unknown.", work={"OBS": "health"},
                    assignees={"OBS": "sre-1"}, required={"A": "OBS", "recovery": "OBS"})
        saved = self.submit("save", 0, task)
        report = self.report(saved, "qa")
        report["checks"][0].update(actual="raw observation", evidence="sample.md line 10")
        report["checks"].append({"id": "recovery", "status": "not_run", "evidence": "no later sample"})
        self.submit("qa", 1, report)
        state = self.cli("resume", "job", agent=".claude")
        self.assertEqual(state["next"], "reported")
        self.assertEqual(state["diagnosis"], task["handoff"])
        self.assertEqual(state["verified"], {"A": "sample.md line 10"})
        self.assertEqual(state["findings"], [report["checks"][1]])
        self.assertNotIn("raw observation", json.dumps(state))

    def test_database_and_monitoring_sources_are_discoverable(self):
        for path in ("db/migration/V1.sql", "src/EventRepository.java", "src/EventController.java",
                     "charts/app-monitoring/values.yaml", "monitoring/secret.yaml"):
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("example")
        sources = self.cli(script="context")["sources"]
        self.assertEqual(sources["database"], ["db/migration/V1.sql", "src/EventRepository.java"])
        self.assertEqual(sources["observability"], ["charts/app-monitoring/values.yaml"])
        self.assertEqual(sources["api-contracts"], ["src/EventController.java"])

    def test_index_updates_only_affected_summaries_and_skips_private_files(self):
        (self.root / "components").mkdir()
        (self.root / "components/Button.tsx").write_text("button")
        (self.root / "components/.env").write_text("private")
        (self.root / "components/link.tsx").symlink_to(self.file)
        palette = self.root / "tailwind.config.ts"
        palette.write_text("navy")
        scan = self.cli(script="context")
        self.assertEqual(scan["sources"]["components"], ["components/Button.tsx"])
        notes = {key: {"version": scan["versions"][key], "summary": key}
                 for key in ("components", "design-system")}
        cached = self.cli("--notes", script="context", data=notes)
        self.assertEqual(cached["changed"], [])
        palette.write_text("gray")
        self.cli("--notes", script="context", data=notes, reject=True)
        refreshed = self.cli(script="context", agent=".claude")
        self.assertEqual(refreshed["changed"], [palette.name])
        self.assertEqual(refreshed["summaries"], {"components": "components"})
        palette.unlink()
        self.assertEqual(self.cli(script="context")["removed"], [palette.name])
