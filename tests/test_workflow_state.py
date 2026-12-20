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

    def test_repeated_failure_survives_restart_and_blocks(self):
        state = self.submit("save", 0, self.handoff)
        report = self.report(state, "reviewer", fail=True)
        self.submit("review", 1, report)
        self.submit("save", 2, self.handoff, agent=".claude")
        repeated = self.submit("review", 3, report, agent=".claude")
        self.assertEqual(repeated["next"], "blocked")
        self.assertEqual(repeated["decision"]["blocked"], {"A": "repeated_failure"})
        self.assertEqual(repeated["attempt"], 2)
        self.submit("save", 4, self.handoff)
        report["checks"][0]["evidence"] = "worker.js:9"
        self.assertEqual(self.submit("review", 5, report)["next"], "reassign")

    def test_stage_order_and_management_commands(self):
        self.submit("save", 0, dict(self.handoff, next="planner"))
        self.submit("save", 1, self.handoff, reject=True)
        self.submit("save", 1, dict(self.handoff, next="architect"))
        self.submit("save", 2, dict(self.handoff, next="developer"))
        self.submit("save", 3, self.handoff)
        cli = Path(__file__).resolve().parents[1] / "jarvis"
        jobs = json.loads(subprocess.check_output([cli, "status", self.root]))
        self.assertEqual(jobs[0]["job"], "job")
        self.file.write_text("changed")
        state = json.loads(subprocess.check_output([cli, "resume", "job", self.root]))
        self.assertTrue(state["stale"])
        self.assertEqual(state["rev"], 4)
