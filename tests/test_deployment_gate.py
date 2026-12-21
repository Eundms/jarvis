"""Exercise the installed pre-apply gate with a local marker as the only side effect."""
import json
import sqlite3
import subprocess
import sys

if __package__:
    from .test_workflow_state import ReleaseWorkflow
else:
    from test_workflow_state import ReleaseWorkflow


class DeploymentGate(ReleaseWorkflow):
    def setUp(self):
        super().setUp()
        saved = self.submit("save", 0, self.task)
        self.submit("qa", 1, self.checks(saved))
        self.observed = dict(version=saved["version"], environment="staging", actor="ci",
                             evidence="jenkins-113", candidate=self.candidate)
        stage = dict(name="staging", previous="none", health="ready", stop="error", recovery="remove")
        self.cli("plan", "job", script="deployment", data=dict(
            version=saved["version"], environments=[stage, dict(stage, name="prod")]))
        self.marker = self.root / "applied"
        self.db = self.root / ".git/jarvis/state.sqlite3"

    def event(self, action, rev, environment="staging", **fields):
        data = dict(version=self.observed["version"], environment=environment, action=action,
                    actor="operator", evidence="approval or observation", **fields)
        return self.cli("record", "job", "--rev", str(rev), script="deployment", data=data)

    def status(self):
        return self.cli("status", "job", script="deployment")

    def launch(self, rev, data, client=".agents", command="begin"):
        script = self.root / client / "skills/jarvis-workflow/scripts/deployment.py"
        payload = self.root / (client + "-observed.json")
        payload.write_text(json.dumps(data))
        return subprocess.Popen(
            ["sh", "-c", '"$@" && echo applied >> applied', "gate", sys.executable,
             "-B", script, command, "job", "--rev", str(rev), payload],
            cwd=self.root, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def deny(self, rev, data, command="begin"):
        before = self.status()
        proc = self.launch(rev, data, command=command)
        out, err = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 2, (out, err))
        self.assertNotIn("Traceback", err)
        self.assertFalse(self.marker.exists())
        self.assertEqual(before, self.status())

    def test_must_approve_the_exact_candidate_before_applying(self):
        self.deny(1, self.observed)
        self.deny(1, dict(self.observed, action="approve"))
        self.event("approve", 1)
        self.deny(1, self.observed)
        for change in (dict(environment="prod"), dict(version="stale"), dict(evidence=" "),
                       dict(candidate=None), dict(candidate=dict(self.candidate, components={})),
                       dict(candidate=dict(self.candidate, rc="different"))):
            with self.subTest(change=change):
                self.deny(2, dict(self.observed, **change))
        components = self.candidate["components"]
        for field in (dict(commit="e" * 40), dict(artifact="sha256:" + "f" * 64)):
            changed = dict(components, web=dict(components["web"], **field))
            self.deny(2, dict(self.observed, candidate=dict(self.candidate, components=changed)))
        self.file.write_text("changed")
        self.deny(2, self.observed)
        self.file.write_text("first")
        self.event("cancel", 2)
        self.deny(3, self.observed)

    def test_start_rechecks_qa_and_approval_inside_transaction(self):
        self.event("approve", 1)
        with sqlite3.connect(self.db) as db:
            raw = db.execute("SELECT state FROM jobs WHERE job='job'").fetchone()[0]
            for change in (dict(verified={}), dict(analysts=["qa"]), dict(last_stage="review"),
                           dict(adaptive={"checks": {"R/risk/privacy": "R"}})):
                broken = dict(json.loads(raw), **change)
                db.execute("UPDATE jobs SET state=? WHERE job='job'", (json.dumps(broken),))
                db.commit()
                self.deny(2, self.observed)
                self.deny(2, dict(self.observed, action="start"), "record")
            db.execute("UPDATE jobs SET state=? WHERE job='job'", (raw,))
            plan = json.loads(db.execute("SELECT state FROM deployments WHERE job='job'").fetchone()[0])
            plan["history"].clear()
            db.execute("UPDATE deployments SET state=? WHERE job='job'", (json.dumps(plan),))
        self.deny(2, self.observed)

    def test_only_one_runner_can_apply_and_recovery_remains_available(self):
        self.event("approve", 1)
        procs = [self.launch(2, self.observed, client) for client in (".agents", ".claude")]
        output = [p.communicate(timeout=20) for p in procs]
        self.assertEqual(sorted(p.returncode for p in procs), [0, 2], output)
        self.assertEqual(self.marker.read_text().splitlines(), ["applied"])
        state = self.status()
        self.assertEqual(state["rev"], 3)
        self.assertEqual(state["environments"][0]["state"], "deploying")
        self.assertEqual([e["action"] for e in state["history"]], ["approve", "start"])
        self.assertEqual(state["history"][-1]["evidence"], "jenkins-113")
        self.file.write_text("changed after start")
        self.event("fail", 3)
        self.event("approve_rollback", 4)
        self.event("rollback", 5, target="none")
        final = self.event("restored", 6, target="none", health="previous state restored")
        self.assertEqual(final["environments"][0]["state"], "rolled_back")

    def test_failure_in_previous_stage_after_approval_stops_production(self):
        self.event("approve", 1)
        self.event("start", 2, candidate=self.candidate)
        self.event("verify", 3, candidate=self.candidate, health="ready")
        self.event("approve", 4, "prod")
        self.event("fail", 5)
        self.deny(6, dict(self.observed, environment="prod"))
