"""Exercise previews, handoffs and role-specific packets from a partial install."""
import json
from pathlib import Path
import subprocess

if __package__:
    from .test_workflow_state import InstalledWorkflow
else:
    from test_workflow_state import InstalledWorkflow


ROOT = Path(__file__).resolve().parents[1]


class AdaptiveWorkflow(InstalledWorkflow):
    def setUp(self):
        super().setUp()
        self.small = dict(self.handoff, goal="버튼 오타 수정", work={"FE": "ui"},
                          assignees={"FE": "dev"}, next="consult")

    def preview(self, **options):
        return self.cli("plan", data=dict(self.small, **options))

    def test_preview_has_no_side_effect_and_matches_both_clients(self):
        (self.root / ".jarvis/config.json").write_text(json.dumps(
            dict(tracker="jira", site_url="https://example.invalid", project_key="TEST")))
        source = self.root / "request.json"
        source.write_text(json.dumps(self.small))
        output = subprocess.check_output([ROOT / "jarvis", "plan", source, self.root], cwd=ROOT)
        p = self.preview()
        self.assertEqual(json.loads(output), p)
        self.assertEqual(self.cli("plan", data=self.small, agent=".claude"), p)
        self.assertFalse((self.root / ".git/jarvis").exists())
        state = self.submit("save", 0, self.small)
        self.assertEqual(p["adaptive"], state["adaptive"])
        self.assertEqual(p["adaptive"]["tier"], "S")
        self.assertEqual(p["team"], {"lead": "frontend", "advisors": []})
        self.assertEqual(p["adaptive"]["independent"], ["review", "qa"])
        self.assertEqual(p["adaptive"]["jira"]["tasks"], {"frontend": ["FE"]})
        self.assertEqual(len(p["adaptive"]["jira"]["subtasks"]), 1)
        self.submit("save", 1, dict(self.small, next="qa"), reject=True)

    def test_work_and_integration_scale_with_evidence(self):
        standard = self.preview(goal="버튼 중복 요청 수정")
        self.assertEqual(standard["adaptive"]["tier"], "M")
        self.assertEqual(self.preview(goal="오타와 클릭 로직 수정")["adaptive"]["tier"], "M")
        self.assertEqual(standard["team"]["advisors"], ["designer"])
        feature = self.preview(flow="feature")
        self.assertEqual(feature["adaptive"]["tier"], "L")
        self.assertEqual(feature["team"]["lead"], "planner")
        many = self.preview(work={"FE": "web", "FE2": "web", "BE": "api"},
                            repositories=["frontend", "backend", "frontend"])
        self.assertEqual(many["adaptive"]["tier"], "L")
        self.assertEqual(many["adaptive"]["groups"], {"frontend": ["FE", "FE2"], "backend": ["BE"]})
        self.assertEqual(many["team"]["advisors"], ["architect"])
        self.assertEqual(many["adaptive"]["checks"], {"FE/risk/integration": "FE"})
        self.assertEqual(self.preview(mode="verify")["adaptive"]["jira"], {"action": "none"})

    def test_risk_overrides_size_and_omitted_risks_do_not_downgrade(self):
        for goal, risk in (("로그인 오타", "auth"), ("결제 오타", "payment"), ("개인 정보 오타", "privacy"),
                           ("운영 DB 오타", "production-data"), ("아키텍처 변경", "architecture"),
                           ("운영 배포", "production"), ("DB migration", "migration")):
            with self.subTest(risk=risk):
                p = self.preview(goal=goal, tier="S", adaptive={"tier": "S"})
                self.assertEqual(p["adaptive"]["tier"], "XL")
                self.assertIn("FE/risk/" + risk, p["adaptive"]["checks"])
        self.assertEqual(self.preview(paths=["app/paymentForm.ts"])["adaptive"]["risks"], ["payment"])
        risky = dict(self.small, risks=["privacy"], signals=["access"], next="review")
        self.submit("save", 0, dict(risky, assignees={}), reject=True)
        saved = self.submit("save", 0, risky)
        self.assertIn("security", saved["team"]["advisors"])
        self.assertEqual(set(saved["required"]), {"A", "FE/risk/privacy", "FE/risk/auth"})
        self.submit("review", 1, self.report(saved, "reviewer"), reject=True)
        self.submit("save", 1, dict(self.small, paths=["unrelated.txt"]), reject=True)
        self.submit("save", 1, dict(self.small, required={"A": "FE", "FE/risk/auth": "other"}), reject=True)
        next_state = self.submit("save", 1, dict(self.small, next="review", risks=[], signals=[]))
        self.assertEqual(next_state["adaptive"]["tier"], "XL")
        self.assertEqual(next_state["required"], saved["required"])
        self.assertIn("security", next_state["team"]["advisors"])
        review = self.report(next_state, "reviewer")
        for key in ("FE/risk/privacy", "FE/risk/auth"):
            review["checks"].append(dict(id=key, status="pass", expected="deny", actual="deny",
                                         evidence="negative test"))
        self.submit("review", 2, review)
        self.submit("qa", 3, self.report(saved, "qa"), reject=True)
        self.submit("qa", 3, dict(review, agent="dev"), reject=True)
        self.assertEqual(self.submit("qa", 3, dict(review, agent="qa"))["next"], "done")

    def test_incident_is_read_only_and_invalid_inputs_fail_closed(self):
        incident = dict(self.small, flow="sre", goal="운영 장애 진단", mode="verify",
                        signals=["incident", "database"], work={"FE": "health"})
        p = self.cli("plan", data=incident)
        self.assertEqual(p["adaptive"]["tier"], "Incident")
        self.assertEqual(p["team"], {"lead": "sre", "advisors": ["dba"]})
        self.assertEqual(p["adaptive"]["jira"], {"action": "none"})
        self.assertEqual(p["adaptive"]["independent"], ["qa"])
        self.cli("plan", data=dict(incident, mode="change"), reject=True)
        for invalid in ({"signals": ["incident"]}, {"risks": ["unknown"]}, {"repositories": "web"},
                        {"work": {}}, {"risks": None}, {"flow": "sre"}, {"paths": [None]}):
            self.cli("plan", data=dict(self.small, **invalid), reject=True)
            self.submit("save", 0, dict(self.small, **invalid), reject=True)

    def test_brief_is_scoped_and_failure_returns_to_owner(self):
        task = dict(self.small, work={"FE": "web", "BE": "api"}, next="review",
                    assignees={"FE": "dev", "BE": "api-dev"}, required={"A": "FE", "B": "BE"})
        state = self.submit("save", 0, task)
        checks = self.report(state, "reviewer", fail=True)
        checks["checks"].append(dict(checks["checks"][0], id="B", evidence="api-only"))
        failed = self.submit("review", 1, checks)
        self.assertEqual(failed["next"], "reassign")
        self.assertEqual({x["agent"] for x in failed["decision"]["assignments"]}, {"dev", "api-dev"})
        packet = self.cli("brief", "job", "FE", agent=".claude")
        cli = subprocess.check_output([ROOT / "jarvis", "brief", "job", "FE", self.root], cwd=ROOT)
        self.assertEqual(packet, json.loads(cli))
        self.assertEqual(packet["required"], ["A"])
        self.assertEqual(packet["agent"], "dev")
        self.assertNotIn("api-only", json.dumps(packet))
        self.assertLess(len(json.dumps(packet)), len(json.dumps(failed)))
        self.assertEqual(packet["version"], state["version"])
        self.file.write_text("edited")
        self.assertTrue(self.cli("brief", "job", "BE")["stale"])
        self.cli("brief", "job", "missing", reject=True)
