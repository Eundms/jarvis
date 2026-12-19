"""Exercise the same handoff the coordinator runs in an installed project."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from jarvis import install


ROOT = Path(__file__).resolve().parents[1]


def check(scenario, cause=None):
    result = {"id": scenario, "status": "pass", "expected": "target",
              "actual": "target", "evidence": "worker.tap"}
    if cause:
        result.update(status="fail", cause=cause, actual="first window")
    return result


class QaRoutingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        install(ROOT, self.project, "feature")
        self.task = {"mode": "change", "version": "v1", "attempt": 1,
                     "required": {"A1": "FE-1", "A2": "BE-1"}}

    def run_route(self, checks, version="v1", *, agent=".agents", invalid=False):
        script = self.project / agent / "skills/jarvis-workflow/scripts/route_qa.py"
        report = {"version": version, "checks": checks}
        (self.project / "task.json").write_text(json.dumps(self.task))
        (self.project / "qa.json").write_text(json.dumps(report))
        result = subprocess.run([sys.executable, script, "task.json", "qa.json"],
                                cwd=self.project, text=True, capture_output=True)
        if invalid:
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, "")
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_only_failed_work_returns_to_its_owner_then_qa_checks_new_version(self):
        result = self.run_route([check("A1"), check("A2", "implementation")])
        self.assertEqual(result["decision"], "reassign")
        self.assertEqual(result["assignments"], [
            {"task": "BE-1", "role": "developer", "ids": ["A2"]}])
        self.task.update(attempt=2, version="v2")
        self.run_route([check("A1"), check("A2")], invalid=True)
        self.run_route([check("A2")], version="v2", invalid=True)
        passed = self.run_route([check("A1"), check("A2")], version="v2")
        self.assertEqual(passed["decision"], "passed")
        self.assertFalse(passed["assignments"])

    def test_multiple_causes_and_grouping_in_both_clients(self):
        self.task["required"].update(A3="BE-1", A4="FE-1")
        for agent in (".agents", ".claude"):
            result = self.run_route([check("A1", "requirement"), check("A2", "design"),
                                     check("A3", "design"), check("A4", "test")], agent=agent)
            self.assertEqual(result["assignments"], [
                {"task": "FE-1", "role": "planner", "ids": ["A1"]},
                {"task": "BE-1", "role": "architect", "ids": ["A2", "A3"]},
                {"task": "FE-1", "role": "qa", "ids": ["A4"]},
            ])

    def test_return_only_failed_tasks_to_their_implementation_specialists(self):
        self.task["required"] = {"A1": "client", "A2": "server", "A3": "schema", "A4": "chart"}
        self.task["owners"] = {"client": "frontend", "server": "backend",
                               "schema": "dba", "chart": "devops"}
        checks = [check("A1", "implementation"), check("A2"), check("A3", "implementation"),
                  check("A4", "implementation")]
        for agent in (".agents", ".claude"):
            self.assertEqual(self.run_route(checks, agent=agent)["assignments"], [
                {"task": "client", "role": "frontend", "ids": ["A1"]},
                {"task": "schema", "role": "dba", "ids": ["A3"]},
                {"task": "chart", "role": "devops", "ids": ["A4"]},
            ])
        self.task["owners"]["server"] = "sre"
        self.run_route(checks, invalid=True)
        del self.task["owners"]["server"]
        self.run_route(checks, invalid=True)

    def test_verification_only_and_retry_limit(self):
        failures = [check("A1", "implementation"), check("A2")]
        self.task.update(mode="verify")
        result = self.run_route(failures)
        self.assertEqual(result["decision"], "report")
        self.assertFalse(result["assignments"])
        self.task.update(mode="change", attempt=3)
        result = self.run_route(failures)
        self.assertEqual(result["decision"], "blocked")
        self.assertEqual(result["blocked"], {"A1": "retry_limit"})
        self.assertFalse(result["assignments"])

    def test_unverified_checks_cannot_pass_or_hide_other_fixes(self):
        skipped = {"id": "A1", "status": "not_run", "evidence": "missing fixture"}
        result = self.run_route([skipped, check("A2", "implementation")])
        self.assertEqual(result["decision"], "reassign")
        self.assertEqual(result["blocked"], {"A1": "not_run"})
        result = self.run_route([skipped, check("A2", "unknown")])
        self.assertEqual(result["decision"], "blocked")
        self.assertFalse(result["assignments"])

    def test_invalid_reports_fail_closed(self):
        for checks in ([], [check("A1"), check("A1")], [check("A1"), check("other")],
                       [check("A1"), check("A2", "typo")],
                       [check("A1"), dict(check("A2"), evidence="")]):
            with self.subTest(checks=checks):
                self.run_route(checks, invalid=True)
        self.task["required"] = {}
        self.run_route([], invalid=True)
