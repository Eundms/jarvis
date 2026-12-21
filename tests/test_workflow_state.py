"""Use installed skills in separate processes, as on a session restart."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jarvis import install


class InstalledWorkflow(unittest.TestCase):
    flow = "issue"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        install(Path(__file__).resolve().parents[1], self.root, self.flow)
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


class DevOpsEngineer(InstalledWorkflow):
    cases = {
        "branch-strategy": ("bases", "integration"),
        "pr-policy": ("protection", "merge"),
        "jenkins": ("environments", "promotion"),
        "jira-version": ("identity", "issues"),
        "release-notes": ("range", "traceability"),
        "deployment-procedure": ("rollout", "rollback"),
        "codex-rules": ("scope", "commands"),
    }

    def setUp(self):
        super().setUp()
        self.task = dict(flow="devops", mode="verify", next="consult", goal="delivery",
                         paths=["worker.js"], work={"P": "pr-policy"}, handoff="check policy")

    def checks(self, state, agent):
        return dict(version=state["version"], agent=agent, checks=[
            dict(id=key, status="pass", expected="scoped", actual="scoped", evidence="test fixture")
            for key in state["required"]
        ])

    def test_individual_and_combined_jobs_use_only_requested_steps(self):
        work = {}
        for i, (domain, checks) in enumerate(self.cases.items()):
            key = f"W{i}"
            work[key] = domain
            state = self.cli("save", key, "--rev", "0", data=dict(self.task, work={key: domain}))
            self.assertEqual(state["team"]["lead"], "devops")
            self.assertEqual(state["owners"], {key: "devops"})
            self.assertEqual(state["skills"], {key: ["jarvis-" + domain, "jarvis-verify"]})
            self.assertEqual(state["required"], {f"{key}/{suffix}": key for suffix in checks})
        saved = self.submit("save", 0, dict(self.task, work=work))
        self.assertEqual(set(saved["team"]["advisors"]), {"security", "sre", "release-manager"})
        self.assertEqual(len(saved["required"]), 14)
        task = dict(self.task, next="qa", work=work, assignees=dict.fromkeys(work, "ops"))
        state = self.submit("save", 1, task, agent=".claude")
        self.submit("qa", 2, self.checks(state, "ops"), reject=True)
        report = self.checks(state, "qa")
        self.submit("qa", 2, dict(report, checks=report["checks"][:-1]), reject=True)
        done = self.submit("qa", 2, report)
        self.assertEqual(done["next"], "done")
        self.assertEqual(set(done["verified"]), set(saved["required"]))
        plan = dict(version=done["version"], environments=[
            dict(name="prod", previous="none", health="ready", stop="unready", recovery="remove")
        ])
        self.cli("plan", "job", script="deployment", data=plan, reject=True)
        self.assertEqual(self.cli("list", script="deployment"), [])

    def test_jenkins_change_can_hand_off_to_documentation_before_review(self):
        task = dict(self.task, mode="change", next="developer", work={"J": "jenkins", "D": "readme"},
                    assignees={"J": "ops"}, required={"D/usage": "D"})
        self.submit("save", 0, task)
        doc = self.submit("save", 1, dict(task, next="document", assignees={"D": "writer"}))
        self.assertEqual(doc["owners"], {"J": "devops", "D": "documentation"})
        self.assertEqual(doc["team"]["lead"], "devops")
        state = self.submit("save", 2, dict(task, next="review"), agent=".claude")
        self.assertEqual(set(state["required"]), {"J/environments", "J/promotion", "D/usage"})
        self.submit("review", 3, self.checks(state, "writer"), reject=True)
        passed = self.submit("review", 3, self.checks(state, "reviewer"))
        self.assertEqual(self.submit("qa", 4, self.checks(passed, "qa"))["next"], "done")

    def test_cannot_bypass_policy_roles_or_release_gates(self):
        for invalid in ({"work": {}}, {"work": {"D": "readme"}}, {"work": {"P": "gitops"}},
                        {"work": {"P": "release"}}, {"work": {"J": "jenkins", "F": "web"}},
                        {"work": {"P": "pr-policy", "R": "release"}}, {"flow": "release"},
                        {"flow": "infra", "work": {"P": "gitops"}, "activities": {"P": "pr-policy"}},
                        {"activities": {"P": "fix"}}, {"activities": {"P": "jenkins"}},
                        {"next": "planner"}, {"next": "qa"}, {"next": "developer"},
                        {"required": {"P/merge": "J"}, "work": {"P": "pr-policy", "J": "jenkins"}},
                        {"mode": "change", "next": "qa", "assignees": {"P": "ops"}}):
            with self.subTest(invalid=invalid):
                self.submit("save", 0, dict(self.task, **invalid), reject=True)
        saved = self.submit("save", 0, dict(self.task, next="qa", assignees={"P": "ops"}))
        report = self.checks(saved, "qa")
        report["checks"][0]["status"] = "not_run"
        self.assertEqual(self.submit("qa", 1, report)["next"], "reported")

    def test_changed_policy_requires_independent_review_and_reassigns_to_owner(self):
        task = dict(self.task, mode="change", next="review", assignees={"P": "ops"})
        saved = self.submit("save", 0, task)
        self.submit("review", 1, self.checks(saved, "ops"), reject=True)
        reviewed = self.submit("review", 1, self.checks(saved, "reviewer"))
        self.submit("qa", 2, self.checks(reviewed, "reviewer"), reject=True)
        report = self.checks(reviewed, "qa")
        report["checks"][0].update(status="fail", actual="missing", cause="implementation",
                                    lesson="test required checks", regression="missing approval")
        failed = self.submit("qa", 2, report)
        self.assertEqual(failed["next"], "reassign")
        self.assertEqual(failed["decision"]["assignments"], [
            {"task": "P", "role": "devops", "ids": [report["checks"][0]["id"]], "agent": "ops"}
        ])
        self.file.write_text("updated")
        retry = self.submit("save", 3, task)
        self.assertNotEqual(retry["version"], reviewed["version"])
        self.assertEqual(retry["required"], saved["required"])

    def test_policy_files_are_detected_and_both_clients_share_context(self):
        files = ["AGENTS.md", "api/AGENTS.override.md", "Jenkinsfile.prod", ".github/CODEOWNERS",
                 ".github/workflows/check.yml", "docs/seoul-release.md"]
        for name in files + ["docs/release-secret.md"]:
            path = self.root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(name)
        before = self.cli(script="context")
        self.assertEqual(set(before["sources"]["devops"]), set(files))
        (self.root / "AGENTS.md").write_text("changed")
        after = self.cli(script="context", agent=".claude")
        self.assertNotEqual(before["versions"]["devops"], after["versions"]["devops"])
        self.assertEqual(after["changed"], ["AGENTS.md"])


class ReleaseWorkflow(InstalledWorkflow):
    def setUp(self):
        super().setUp()
        self.candidate = {
            "product_version": "2.1.0", "rc": "2.1.0-rc.1",
            "components": {
                "web": {"commit": "a" * 40, "artifact": "sha256:" + "b" * 64},
                "gitops": {"commit": "c" * 40, "artifact": "git:" + "c" * 40},
            },
        }
        self.task = dict(flow="release", mode="verify", goal="check candidate",
                         paths=["worker.js"], next="qa", handoff="review release evidence",
                         work={"R": "release"}, assignees={"R": "manager"}, candidate=self.candidate)

    def checks(self, state):
        checks = [dict(id=key, status="pass", evidence="RC build 17", expected="ok", actual="ok")
                  for key in state["required"]]
        identity = next(check for check in checks if check["id"] == "R/candidate")
        identity.update(expected=self.candidate["rc"], actual=self.candidate["rc"],
                        candidate=self.candidate)
        return dict(version=state["version"], agent="qa", checks=checks)


class ReleaseTests(ReleaseWorkflow):
    def test_manager_in_partial_install_and_independent_qa(self):
        consult = dict(self.task, next="consult")
        del consult["candidate"], consult["assignees"]
        state = self.submit("save", 0, consult)
        self.assertEqual(state["team"]["lead"], "release-manager")
        self.assertEqual(state["owners"], {"R": "release-manager"})
        self.assertEqual(state["skills"]["R"], ["jarvis-release", "jarvis-verify"])
        self.assertEqual(set(state["required"]), {"R/candidate", "R/scope", "R/compatibility",
                                                  "R/acceptance", "R/rollout", "R/rollback"})
        self.submit("save", 1, dict(self.task, assignees={}), reject=True)
        saved = self.submit("save", 1, self.task)
        self.assertFalse(self.cli("resume", "job", agent=".claude")["stale"])
        report = self.checks(saved)
        self.submit("qa", 2, dict(report, agent="manager"), reject=True)
        self.submit("qa", 2, dict(report, checks=report["checks"][:-1]), reject=True)
        report["checks"][0]["evidence"] = ""
        self.submit("qa", 2, report, reject=True)
        done = self.submit("qa", 2, self.checks(saved), agent=".claude")
        self.assertEqual(done["next"], "done")
        self.assertEqual(done["candidate"], self.candidate)
        self.assertEqual(set(done["verified"]), set(saved["required"]))

    def test_release_qa_cannot_impersonate_a_distinct_agent_with_whitespace(self):
        self.submit("save", 0, dict(self.task, assignees={"R": " \t"}), reject=True)
        state = self.submit("save", 0, dict(self.task, assignees={"R": " manager\t"},
                                           analysts=["\nops "]))
        report = self.checks(state)
        for actor in ("manager", "manager ", "\tmanager", "ops", "  ", ""):
            self.submit("qa", 1, dict(report, agent=actor), reject=True)
        self.assertEqual(state["assignees"]["R"], "manager")
        self.assertEqual(state["analysts"], ["manager", "ops"])
        done = self.submit("qa", 1, dict(report, agent=" qa "))
        self.assertEqual(done["last_agent"], "qa")

    def test_unpinned_input_and_wrong_flow_rejected(self):
        for change in ({"mode": "change", "next": "consult"}, {"flow": "issue"},
                       {"work": {"R": "gitops"}}, {"next": "planner"}, {"candidate": {}},
                       {"candidate": dict(self.candidate, components={})}):
            self.submit("save", 0, dict(self.task, **change), reject=True)
        for commit, artifact in (("main", "git:main"), ("0" * 40, "git:" + "0" * 40),
                                 ("a" * 40, "latest"), ("a" * 40, "git:" + "b" * 40)):
            candidate = dict(self.candidate, components={"web": dict(commit=commit, artifact=artifact)})
            self.submit("save", 0, dict(self.task, candidate=candidate), reject=True)

    def test_changed_artifact_invalidates_a_pass_even_if_checkout_did_not_change(self):
        saved = self.submit("save", 0, self.task)
        report = self.checks(saved)
        self.candidate["components"]["web"]["artifact"] = "sha256:" + "d" * 64
        self.submit("qa", 1, report, reject=True)
        self.submit("save", 1, self.task, reject=True)
        other = self.cli("save", "other", "--rev", "0", data=self.task)
        self.assertNotEqual(other["version"], saved["version"])
        self.cli("qa", "other", "--rev", "1", data=report, reject=True)
        self.file.write_text("changed")
        self.assertTrue(self.cli("resume", "other")["stale"])
        self.cli("qa", "other", "--rev", "1", data=self.checks(other), reject=True)

    def test_failure_or_unverified_rollback_is_not_ready(self):
        for status in ("fail", "not_run"):
            state = self.cli("save", status, "--rev", "0", data=self.task)
            report = self.checks(state)
            rollback = next(c for c in report["checks"] if c["id"] == "R/rollback")
            rollback.update(status=status, actual="missing", cause="implementation",
                            lesson="record the last build", regression="locate previous image")
            result = self.cli("qa", status, "--rev", "1", data=report)
            self.assertEqual(result["next"], "reported")
            self.assertIn("R/rollback", result["decision"]["blocked"])


class DeploymentTests(ReleaseWorkflow):
    def setUp(self):
        super().setUp()
        self.saved = self.submit("save", 0, self.task)
        self.version = self.saved["version"]
        self.stage = dict(name="staging", previous="none", health="smoke test", stop="HTTP 500",
                          recovery="remove first installation")
        self.prod = dict(self.stage, name="production", previous="sha256:" + "d" * 64,
                         recovery="restore previous image")
        self.plan = dict(version=self.version, environments=[self.stage, self.prod])
        self.other = dict(self.candidate, rc="2.1.0-rc.2")

    def deploy(self, action, *args, **kwargs):
        return self.cli(action, "job", *args, script="deployment", **kwargs)

    def prepare(self):
        self.submit("qa", 1, self.checks(self.saved))
        return self.deploy("plan", data=self.plan)

    def event(self, action, rev, environment="staging", reject=False, **fields):
        payload = dict(version=self.version, environment=environment, action=action,
                       actor="operator", evidence="pipeline 23")
        payload.update(fields)
        return self.deploy("record", "--rev", str(rev), data=payload, reject=reject)

    def test_requires_passed_release_qa_and_fresh_evidence(self):
        self.deploy("plan", data=self.plan, reject=True)
        report = self.checks(self.saved)
        report["checks"][0].update(status="not_run", cause="unknown", actual="unavailable")
        self.submit("qa", 1, report)
        self.deploy("plan", data=self.plan, reject=True)
        saved = self.cli("save", "ready", "--rev", "0", data=self.task)
        self.cli("qa", "ready", "--rev", "1", data=self.checks(saved))
        self.file.write_text("second build")
        self.cli("plan", "ready", script="deployment", data=self.plan, reject=True)

    def test_unrelated_qa_pass_cannot_authorize_a_deployment(self):
        issue = self.cli("save", "fix", "--rev", "0", data=self.handoff)
        reviewed = self.cli("review", "fix", "--rev", "1", data=self.report(issue, "reviewer"))
        done = self.cli("qa", "fix", "--rev", "2", data=self.report(reviewed, "qa"))
        self.assertEqual(done["next"], "done")
        self.cli("plan", "fix", script="deployment", data=dict(self.plan, version=done["version"]),
                 reject=True)

    def test_rejects_ambiguous_environment_or_unpinned_previous_version(self):
        self.submit("qa", 1, self.checks(self.saved))
        for environments in ([], [self.stage, self.stage], [dict(self.prod, previous="latest")],
                             [dict(self.prod, stop=" ")], [dict(self.prod, recovery="")]):
            with self.subTest(environments=environments):
                self.deploy("plan", data=dict(self.plan, environments=environments), reject=True)
        self.deploy("plan", data=dict(self.plan, version="other"), reject=True)
        plan = self.deploy("plan", data=self.plan)
        self.assertEqual(plan["rev"], 1)
        self.assertEqual(plan["team"]["lead"], "devops")
        self.assertEqual(set(plan["team"]["advisors"]), {"qa", "sre", "release-manager"})
        self.deploy("plan", data=self.plan, reject=True)

    def test_promotion_requires_per_environment_approval_and_verified_candidate(self):
        plan = self.prepare()
        self.assertIn("approve", plan["environments"][0]["recordable"])
        self.assertNotIn("approve", plan["environments"][1]["recordable"])
        self.assertTrue(plan["environments"][1]["promotion_blocker"])
        original = self.cli("resume", "job")
        self.event("approve", 1, "production", reject=True)
        self.event("start", 1, candidate=self.candidate, reject=True)
        self.event("approve", 1, evidence=" ", reject=True)
        self.event("approve", 1, actor=" ", reject=True)
        self.event("approve", 1, version="other", reject=True)
        self.event("approve", 1)
        self.event("start", 1, candidate=self.candidate, reject=True)
        self.event("start", 2, candidate=self.other, reject=True)
        self.event("start", 2, candidate=self.candidate)
        self.event("approve", 3, "production", reject=True)
        self.event("verify", 3, candidate=self.candidate, reject=True)
        self.event("verify", 3, candidate=self.other, health="green", reject=True)
        self.event("verify", 3, candidate=self.candidate, health="smoke test passed")
        self.event("start", 4, "production", candidate=self.candidate, reject=True)
        self.event("approve", 4, "production")
        self.event("start", 5, "production", candidate=self.candidate)
        self.event("verify", 6, "production", candidate=self.candidate, health="HTTP 200")
        status = self.deploy("status", agent=".claude")
        self.assertEqual([e["state"] for e in status["environments"]], ["verified", "verified"])
        self.assertEqual(status["candidate"], self.candidate)
        self.assertEqual(status["rev"], 7)
        self.assertEqual([event["rev"] for event in status["history"]], list(range(2, 8)))
        self.assertEqual(status["history"][-1]["health"], "HTTP 200")
        listing, = self.cli("list", script="deployment")
        self.assertEqual(listing["rc"], self.candidate["rc"])
        self.assertEqual(listing["environments"], {"staging": "verified", "production": "verified"})
        self.assertEqual(self.cli("resume", "job"), original)

    def test_cancel_revokes_approval(self):
        self.prepare()
        self.event("approve", 1)
        self.event("cancel", 2, evidence="release withdrawn")
        self.event("start", 3, candidate=self.candidate, reject=True)
        self.event("approve", 3, "production", reject=True)

    def test_stale_release_blocks_promotion_but_keeps_rollback_available(self):
        self.prepare()
        self.event("approve", 1)
        self.event("start", 2, candidate=self.candidate)
        self.file.write_text("changed during deployment")
        status = self.deploy("status")
        self.assertTrue(status["stale"])
        self.assertEqual(status["environments"][0]["recordable"], ["fail"])
        self.event("verify", 3, candidate=self.candidate, health="green", reject=True)
        self.event("fail", 3, evidence="HTTP 500")
        self.event("approve", 4, "production", reject=True)
        self.event("rollback", 4, target="none", reject=True)
        self.event("approve_rollback", 4)
        self.event("rollback", 5, target=self.prod["previous"], reject=True)
        self.event("rollback", 5, target="none")
        self.event("rollback_failed", 6, evidence="cleanup failed")
        self.event("approve_rollback", 7)
        self.event("rollback", 8, target="none")
        self.event("restored", 9, target=self.prod["previous"], health="green", reject=True)
        self.event("restored", 9, target="none", health=" ", reject=True)
        result = self.event("restored", 9, target="none", health="installation removed")
        self.assertEqual(result["environments"][0]["state"], "rolled_back")
        self.assertEqual(result["environments"][1]["state"], "pending")
        self.assertIn("rollback_failed", [event["action"] for event in result["history"]])
        self.assertEqual(result["history"], self.deploy("status")["history"])

    def test_failure_after_verification_prevents_promotion(self):
        self.prepare()
        self.event("approve", 1)
        self.event("start", 2, candidate=self.candidate)
        self.event("verify", 3, candidate=self.candidate, health="smoke test passed")
        self.event("fail", 4, evidence="error rate above threshold")
        self.event("approve", 5, "production", reject=True)
        self.assertEqual(self.deploy("status")["environments"][0]["state"], "failed")

    def test_late_failure_blocks_an_approved_target_and_preserves_rollback_history(self):
        self.prepare()
        self.event("approve", 1)
        self.event("start", 2, candidate=self.candidate)
        self.event("verify", 3, candidate=self.candidate, health="smoke test passed")
        self.event("approve", 4, "production")
        self.event("fail", 5, evidence="staging smoke regressed")
        self.event("start", 6, "production", candidate=self.candidate, reject=True)
        self.assertEqual(self.deploy("status")["environments"][1]["recordable"], ["cancel"])
        self.event("cancel", 6, "production")
        self.event("approve_rollback", 7)
        self.event("rollback", 8, target="none")
        done = self.event("restored", 9, target="none", health="previous routes restored")
        self.assertEqual([e["rev"] for e in done["history"]], list(range(2, 11)))
        self.assertEqual([e["state"] for e in done["environments"]], ["rolled_back", "cancelled"])


class ActivityTests(InstalledWorkflow):
    flow = "maintenance"

    def setUp(self):
        super().setUp()
        self.change = dict(self.handoff, flow="maintenance", work={"R": "service", "P": "service"},
                           activities={"R": "refactor", "P": "performance"}, next="baseline",
                           required={}, developers=[], handoff="Compare repeatable results")
        self.before = {
            "R": {"behavior": "same fee", "problem": "duplicate rules",
                  "goal": "one rule", "evidence": "fee tests"},
            "P": {"behavior": "same labels", "metric": "reads", "unit": "count", "value": 60,
                  "direction": "lower", "target": 3, "conditions": "fixed batch", "evidence": "counter"},
        }

    def checks(self, state, actor="qa"):
        results = []
        for key in state["required"]:
            baseline = state.get("baselines", {}).get(state["required"][key], {})
            field = "goal" if key.endswith("/structure") else "behavior"
            value = baseline.get(field, "verified")
            results.append(dict(id=key, status="pass", evidence="independent confirmation",
                                expected=value, actual=value))
        return dict(version=state["version"], agent=actor, checks=results)

    def reviewed(self):
        self.submit("save", 0, dict(self.change, baselines=self.before))
        self.file.write_text("refactored")
        saved = self.submit("save", 1, dict(self.change, next="review", assignees={"R": "be", "P": "be"}))
        self.submit("review", 2, self.checks(saved, "be"), reject=True)
        return self.submit("review", 2, self.checks(saved, "reviewer"))

    def test_same_owner_has_distinct_skills_and_immutable_baselines(self):
        self.submit("save", 0, dict(self.change, next="developer"), reject=True)
        self.submit("save", 0, dict(self.change, baselines={"R": self.before["R"]}), reject=True)
        state = self.submit("save", 0, dict(self.change, baselines=self.before))
        self.assertEqual(state["owners"], {"R": "backend", "P": "backend"})
        self.assertEqual(state["team"], {"lead": "backend", "advisors": ["performance"]})
        self.assertIn("jarvis-refactor", state["skills"]["R"])
        self.assertEqual(state["skills"]["P"].count("jarvis-benchmark"), 2)
        self.assertEqual(set(state["required"]), {"R/behavior", "R/structure", "P/behavior", "P/measurement"})
        self.submit("save", 1, dict(self.change, activities={"P": "debt"}), reject=True)
        self.submit("save", 1, dict(self.change, baselines={"P": dict(self.before["P"], value=100)}), reject=True)
        self.submit("save", 1, dict(self.change, required={"P/measurement": "R"}), reject=True)
        self.assertEqual(self.cli("resume", "job", agent=".claude")["baselines"]["P"]["value"], 60)

    def test_qa_rejects_false_pass_and_keeps_verified_measurement(self):
        state = self.reviewed()
        report = self.checks(state)
        checks = {check["id"]: check for check in report["checks"]}
        measure = checks["P/measurement"]
        sample = dict(metric="reads", unit="count", conditions="fixed batch", value=3)
        measure.update(expected="at most 3", actual="3")
        self.submit("qa", 3, report, reject=True)
        for invalid in (dict(value=4), dict(value=60), dict(value=True), dict(value=-1),
                        dict(value=float("nan")), dict(unit="ms"), dict(conditions="warm cache")):
            measure["sample"] = dict(sample, **invalid)
            self.submit("qa", 3, report, reject=True)
        measure["sample"] = sample
        for key, bad in (("R/behavior", "changed fee"), ("R/structure", "duplicate rules")):
            saved = checks[key]["actual"]
            checks[key]["actual"] = bad
            self.submit("qa", 3, report, reject=True)
            checks[key]["actual"] = saved
        done = self.submit("qa", 3, report, agent=".claude")
        self.assertEqual(done["next"], "done")
        self.assertEqual(done["measurements"], {"P": 3})
        self.assertEqual(done["baselines"]["P"]["value"], 60)

    def test_throughput_must_increase_and_missing_results_block_completion(self):
        self.before["P"].update(metric="throughput", unit="items/s", direction="higher",
                                target=100, value=50)
        state = self.reviewed()
        report = self.checks(state)
        measurement = next(c for c in report["checks"] if c["id"] == "P/measurement")
        measurement.update(sample=dict(metric="throughput", unit="items/s",
                                       conditions="fixed batch", value=99))
        self.submit("qa", 3, report, reject=True)
        measurement["sample"]["value"] = 100
        behavior = next(c for c in report["checks"] if c["id"] == "R/behavior")
        behavior.update(status="not_run", evidence="baseline runner unavailable")
        state = self.submit("qa", 3, report)
        self.assertEqual(state["next"], "blocked")
        self.assertEqual(state["measurements"], {"P": 100})

    def test_qa_failed_measurement_returns_only_that_task_and_pins_first_result(self):
        state = self.reviewed()
        report = self.checks(state)
        measurement = next(c for c in report["checks"] if c["id"] == "P/measurement")
        measurement.update(status="fail", cause="implementation", actual="60 calls",
                           lesson="cache misses", regression="repeat absent keys")
        failed = self.submit("qa", 3, report)
        self.assertEqual(failed["decision"]["assignments"],
                         [dict(task="P", role="backend", agent="be", ids=["P/measurement"])])
        retry = dict(self.change, next="developer")
        del retry["work"], retry["activities"]
        resumed = self.submit("save", 4, retry)
        self.assertEqual(resumed["baselines"], state["baselines"])
        self.assertEqual(resumed["skills"], state["skills"])

    def test_lead_only_for_cross_module_or_debt_and_no_write_on_analysis(self):
        task = dict(self.change, work={"T": "web"}, activities={"T": "refactor"}, mode="verify", next="consult")
        state = self.submit("save", 0, task)
        self.assertEqual(state["team"], {"lead": "frontend", "advisors": []})
        state = self.submit("save", 1, dict(task, signals=["cross-module"]))
        self.assertEqual(state["team"]["lead"], "tech-lead")
        self.submit("save", 2, dict(task, next="developer"), reject=True)
        for activity, suffix, role in (("debt", "debt", "tech-lead"), ("security", "protection", "security")):
            saved = self.cli("save", activity, "--rev", "0", data=dict(task, activities={"T": activity}))
            self.assertIn("T/" + suffix, saved["required"])
            self.assertIn(role, [saved["team"]["lead"], *saved["team"]["advisors"]])

    def test_rejects_invalid_role_activity_combinations(self):
        for values in (dict(activities={}), dict(activities={"R": "performance", "P": "feature"}),
                       dict(activities={"U": "debt"}), dict(work={"R": "readme"}, activities={"R": "refactor"})):
            self.submit("save", 0, dict(self.change, next="consult", **values), reject=True)

    def test_catalog_resolves_shared_skills_in_both_installations(self):
        for client in (".agents", ".claude"):
            catalog = self.cli(script="team", agent=client)
            for role in ("frontend", "backend"):
                self.assertTrue({"feature", "fix", "refactor", "performance"}.issubset(catalog[role]))
            for capabilities in catalog.values():
                for workflow in capabilities.values():
                    for skill in workflow:
                        self.assertTrue((self.root / client / "skills" / skill / "SKILL.md").is_file(), skill)


class DesignerTests(InstalledWorkflow):
    flow = "design"

    def test_designer_handoff_and_frontend_rework_stay_separate(self):
        task = dict(self.handoff, flow="feature", work={"D": "design", "FE": "ui"},
                    assignees={"D": "designer-1", "FE": "web-1"}, developers=[])
        state = self.submit("save", 0, task)
        self.assertEqual(state["team"]["advisors"], [])
        self.assertEqual(state["owners"], {"D": "designer", "FE": "frontend"})
        self.assertEqual(state["activities"], {"D": "design", "FE": "feature"})
        report = self.report(state, "reviewer", fail=True)
        for suffix in ("states", "system"):
            report["checks"].append(dict(report["checks"][0], id="D/" + suffix, cause="design"))
        result = self.submit("review", 1, report)
        self.assertEqual(result["decision"]["assignments"], [
            dict(task="FE", role="frontend", agent="web-1", ids=["A"]),
            dict(task="D", role="designer", agent="designer-1", ids=["D/states", "D/system"])])

    def test_design_only_has_no_implementation_stage_and_requires_its_own_checks(self):
        task = dict(self.handoff, flow="design", work={"D": "design"}, next="design",
                    required={}, developers=[])
        self.submit("save", 0, dict(task, next="developer"), reject=True)
        self.submit("save", 0, dict(task, mode="verify"), reject=True)
        self.submit("save", 0, dict(task, work={"D": "ui"}), reject=True)
        saved = self.submit("save", 0, task)
        self.assertEqual(saved["team"]["lead"], "designer")
        self.assertEqual(saved["required"], {"D/states": "D", "D/system": "D"})
        self.assertIn("jarvis-ui-design", saved["skills"]["D"])
        self.assertFalse((self.root / ".agents/skills/jarvis-feature-workflow").exists())


class StandardsTests(InstalledWorkflow):
    flow = "standards"

    def setUp(self):
        super().setUp()
        self.index = self.root / "docs/jarvis/standards.json"
        self.index.parent.mkdir(parents=True)
        self.records = {}
        for key, kind, path in (("SCR", "screen", "docs/product/screens/search.md"),
                                ("FEAT", "feature", "specs/search/spec.md"),
                                ("DS", "system", "docs/design-system/button.md")):
            source = self.root / path
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text(key + " original")
            self.records[key] = dict(kind=kind, path=path, status="approved", basis="existing spec")
        self.records["SCR"].update(scope=["worker.js"], uses=["FEAT"])
        self.records["FEAT"].update(uses=["DS"])
        self.publish()
        self.handoff.update(work={"FE": "ui"}, next="developer")

    def publish(self):
        self.index.write_text(json.dumps(self.records))

    def test_local_references_survive_git_exclusion_and_invalidate_summaries(self):
        (self.root / ".git/info/exclude").write_text("/docs/\n/specs/\n")
        ctx = self.cli(script="context")
        source = self.records["SCR"]["path"]
        self.assertIn(source, ctx["sources"]["product-specs"])
        self.assertIn(self.records["DS"]["path"], ctx["sources"]["design-system"])
        (self.root / source).write_text("updated")
        changed = self.cli(script="context")
        self.assertIn(source, changed["changed"])
        self.assertNotEqual(ctx["versions"]["product-specs"], changed["versions"]["product-specs"])

    def test_refs_preview_matches_handoff_without_creating_jobs(self):
        self.records["ALT"] = dict(self.records["SCR"], status="draft")
        self.publish()
        paths = ["worker.js", "worker.jsx"]
        args = [Path(__file__).resolve().parents[1] / "jarvis", "refs", self.root, *paths]
        preview = json.loads(subprocess.check_output(args, cwd=self.root))
        self.assertEqual(preview, self.cli(*paths, script="standards", agent=".claude"))
        self.assertFalse((self.root / ".git/jarvis/state.sqlite3").exists())
        self.assertEqual(preview["worker.js"]["direct"], ["SCR"])
        self.assertEqual(preview["worker.js"]["drafts"], ["ALT"])
        self.assertFalse(preview["worker.jsx"]["standards"])
        result = self.submit("save", 0, self.handoff)
        self.assertEqual(sorted(preview["worker.js"]["standards"]), result["bindings"]["FE"])
        self.cli("../outside", script="standards", reject=True)
        self.index.unlink()
        self.cli("worker.js", script="standards", reject=True)

    def test_planning_document_can_enter_review_without_product_changes(self):
        task = dict(self.handoff, flow="standards", work={"P": "product-plan"},
                    assignees={"P": "planner"}, required={}, next="consult")
        self.submit("save", 0, task)
        self.submit("save", 1, dict(task, next="planner"))
        self.submit("save", 2, dict(task, next="qa"), reject=True)
        self.submit("save", 2, dict(task, next="review"))

    def report_with_references(self, state, agent):
        report = self.report(state, agent)
        for key in state["bindings"]["FE"]:
            report["checks"].append(dict(id=f"FE/ref/{key}", status="pass", expected="same",
                                         actual="same", evidence=f"{key} button test"))
        return report

    def test_scope_resolves_transitive_rules_and_checks_both_review_and_qa(self):
        ctx = self.cli(script="context")
        self.assertEqual(set(ctx["used_by"]["DS"]), {"FEAT", "SCR"})
        self.assertIn("specs/search/spec.md", ctx["sources"]["product-specs"])
        state = self.submit("save", 0, self.handoff)
        self.assertEqual(state["bindings"], {"FE": ["DS", "FEAT", "SCR"]})
        self.assertIn("docs/design-system/button.md", state["paths"])
        review = self.submit("save", 1, dict(self.handoff, next="review"))
        self.submit("review", 2, self.report(review, "r"), reject=True)
        report = self.report_with_references(review, "r")
        self.submit("review", 2, report)
        report["agent"] = "q"
        report["checks"][1]["evidence"] = "generic pass"
        self.submit("qa", 3, report, reject=True)
        done = self.submit("qa", 3, self.report_with_references(review, "q"), agent=".claude")
        self.assertEqual(done["next"], "done")
        self.assertIn("FE/ref/DS", done["verified"])

    def test_cannot_silently_change_or_drop_an_agreed_reference(self):
        saved = self.submit("save", 0, dict(self.handoff, next="review"))
        source = self.root / self.records["FEAT"]["path"]
        source.write_text("changed expectations")
        self.assertTrue(self.cli("resume", "job")["stale"])
        self.submit("review", 1, self.report_with_references(saved, "r"), reject=True)
        self.submit("save", 1, self.handoff, reject=True)
        source.write_text("FEAT original")
        self.records["SCR"]["scope"] = []
        self.publish()
        self.submit("save", 1, dict(self.handoff, bindings={"FE": []}), reject=True)

    def test_multi_task_binding_and_draft_handling(self):
        task = dict(self.handoff, work={"FE": "web", "BE": "api"})
        self.submit("save", 0, task, reject=True)
        task["bindings"] = {"FE": ["SCR"], "BE": ["FEAT"]}
        saved = self.submit("save", 0, task)
        self.assertNotIn("BE/ref/SCR", saved["required"])
        self.assertEqual(saved["required"]["BE/ref/FEAT"], "BE")
        self.records["SCR"]["status"] = "draft"
        self.publish()
        self.cli("save", "draft", "--rev", "0", data=task, reject=True)
        new = self.cli("save", "unrelated", "--rev", "0", data=self.handoff)
        self.assertEqual(new["standards"], {})

    def test_invalid_references_cannot_enter_review(self):
        for update in (dict(status="draft"), dict(path="../outside.md"), dict(uses=["missing"]),
                       dict(basis=""), dict(path="missing.md")):
            original = self.records["DS"].copy()
            self.records["DS"].update(update)
            self.publish()
            self.assertIn("standards_error", self.cli(script="context"))
            self.submit("save", 0, self.handoff, reject=True)
            self.records["DS"] = original

    def test_separate_authors_and_designer_only_rework(self):
        task = dict(self.handoff, flow="standards", work={"P": "product-plan", "D": "design-system"},
                    assignees={"P": "planner-1", "D": "designer-1"}, required={}, next="review")
        self.submit("save", 0, dict(task, next="developer"), reject=True)
        saved = self.submit("save", 0, task)
        self.assertEqual(saved["owners"], {"P": "planner", "D": "designer"})
        self.assertEqual(set(saved["required"]), {"P/intent", "P/acceptance", "D/tokens", "D/components"})
        report = self.report(saved, "r")
        report["checks"] = [dict(report["checks"][0], id=key) for key in saved["required"]]
        self.submit("review", 1, report)
        check = next(c for c in report["checks"] if c["id"] == "D/tokens")
        check.update(status="fail", cause="design", actual="missing token",
                     lesson="check token name", regression="compare CSS")
        result = self.submit("qa", 2, dict(report, agent="q"))
        self.assertEqual(result["decision"]["assignments"], [
            {"task": "D", "role": "designer", "agent": "designer-1", "ids": ["D/tokens"]}])

    def test_audit_does_not_require_creating_an_index(self):
        self.index.unlink()
        task = dict(self.handoff, flow="standards", work={"P": "product-plan"}, mode="verify",
                    required={}, next="consult", developers=[], paths=["specs/search/spec.md"])
        self.submit("save", 0, dict(task, next="planner"), reject=True)
        state = self.submit("save", 0, dict(task, next="qa"))
        self.assertEqual(state["owners"], {"P": "planner"})
        self.assertFalse(self.index.exists())

    def test_scope_matches_path_components_and_excludes_retired_records(self):
        self.records["SCR"]["scope"] = ["src/search"]
        self.records["OLD"] = dict(self.records["SCR"], status="retired")
        self.publish()
        nearby = dict(self.handoff, paths=["src/search-extra/view.ts"])
        self.assertFalse(self.submit("save", 0, nearby)["bindings"])
        current = dict(self.handoff, paths=["src/search/view.ts"])
        saved = self.submit("save", 1, current)
        self.assertEqual(saved["bindings"]["FE"], ["DS", "FEAT", "SCR"])


class WorkflowStateTests(InstalledWorkflow):
    def test_normalized_author_and_reviewer_remain_excluded(self):
        state = self.submit("save", 0, dict(self.handoff, developers=[" dev "]))
        self.submit("review", 1, self.report(state, "dev"), reject=True)
        reviewed = self.submit("review", 1, self.report(state, " reviewer "))
        self.assertEqual(reviewed["reviewer"], "reviewer")
        for actor in ("reviewer", "reviewer\t", " dev", " \n"):
            self.submit("qa", 2, self.report(state, actor), reject=True)
        self.assertEqual(self.submit("qa", 2, self.report(state, "qa"))["next"], "done")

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
        self.assertEqual(state["team"], {"lead": "planner", "advisors": ["designer", "security"]})
        self.assertEqual(state["adaptive"]["tier"], "XL")
        self.assertEqual(state["required"], {"A": "W2", "W1/risk/auth": "W1", "W3/risk/migration": "W3"})
        self.submit("review", 1, self.report(state, "reviewer"), reject=True)

        def report(current, actor, fail=False):
            payload = self.report(current, actor, fail)
            for key in ("W1/risk/auth", "W3/risk/migration"):
                payload["checks"].append(dict(id=key, status="pass", expected="safe",
                                              actual="safe", evidence="permission and migration fixture"))
            return payload

        self.submit("review", 1, report(state, "data-1"), reject=True)
        failed = self.submit("review", 1, report(state, "reviewer", fail=True), agent=".claude")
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
        self.submit("review", 3, report(state, "r"), reject=True)
        self.submit("review", 3, report(saved, "api-1"), reject=True)
        reviewed = self.submit("review", 3, report(saved, "r"))
        failed = self.submit("qa", 4, report(reviewed, "qa", fail=True))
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
