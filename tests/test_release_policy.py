import json
from pathlib import Path
import subprocess
import sys
import unittest

from test_workflow_state import ReleaseWorkflow

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared/skills/jarvis-workflow/scripts"))
import branches

P = branches.policy(ROOT / "examples/vvue/policy.json")
P.pop("deployment_record")
P.pop("qa")
P["environments"] = ["staging","seoul"]


class BranchPolicy(unittest.TestCase):
    def test_routes(self):
        for head, base in [("feature/KAN-1-login","develop"), ("bugfix/KAN-2-fix","develop"),
                           ("release-fix/KAN-4-api","release/1.2.3"), ("hotfix/KAN-9-api","master"),
                           ("release/1.2.3","master"), ("master","develop"), ("master","release/1.2.3")]:
            branches.route(P, head, base)
        for head, base in [("feature/KAN-1-login","master"), ("codex/test","develop"),
                           ("hotfix/KAN-9-api","develop"), ("feature/ABC-4-login","develop"),
                           ("release/01.0.0","master"), ("release-fix/KAN-2-api","develop")]:
            with self.assertRaises(ValueError):
                branches.route(P, head, base)

    def test_push(self):
        for branch in ["master", "develop", "release/1.2.0", "codex/old"]:
            ref = "refs/heads/" + branch
            with self.assertRaises(ValueError):
                branches.hook(P, "pre-push", [], f"{ref} abc {ref} def")


class Staging(ReleaseWorkflow):
    def setUp(self):
        super().setUp()
        rules = dict(P, components={"web":"frontend", "gitops":"gitops"})
        rules.pop("github")
        (self.root / ".jarvis/policy.json").write_text(json.dumps(rules))
        saved = self.submit("save", 0, self.task)
        self.submit("qa", 1, self.checks(saved))
        stage = dict(name="staging", previous="none", health="ready", stop="error", recovery="remove")
        plan = dict(version=saved["version"], environments=[stage,dict(stage,name="seoul")])
        self.cli("plan","job",script="deployment",data=dict(plan,environments=[stage]),reject=True)
        self.cli("plan","job",script="deployment",data=plan)
        self.version = saved["version"]
        self.event("approve",1)
        self.event("start",2,candidate=self.candidate)
        result = self.event("verify",3,candidate=self.candidate,health="ready")
        self.assertEqual(result["environments"][0]["state"],"awaiting_qa")

    def event(self, action, rev, env="staging", actor="ops", reject=False, **extra):
        data = dict(action=action, version=self.version, actor=actor, environment=env, evidence="run 12", **extra)
        return self.cli("record","job","--rev",str(rev),script="deployment",data=data,reject=reject)

    def test_promotion(self):
        self.event("approve",4,"seoul",reject=True)
        report = dict(candidate=self.candidate,acceptance="test 1",regression="test 2")
        for actor in ("manager","ops"," MANAGER "):
            self.event("qa-pass",4,actor=actor,reject=True,**report)
        self.event("qa-pass",4,actor="qa",reject=True,**dict(report,regression=""))
        self.event("qa-pass",4,actor="qa",**report)
        self.event("approve",5,"seoul")
        self.event("start",6,"seoul",candidate=dict(self.candidate,rc="2.1.0-rc.2"),reject=True)
        self.event("start",6,"seoul",candidate=self.candidate)
        self.event("verify",7,"seoul",candidate=self.candidate,health="ready")

    def test_failure(self):
        self.event("fail",4)
        self.event("approve",5,"seoul",reject=True)

    def test_slot_and_rc_numbers(self):
        import sqlite3
        import promotion
        state = self.cli("status","job",script="deployment")
        with sqlite3.connect(":memory:") as db:
            db.execute("create table deployments(state text)")
            db.execute("insert into deployments values(?)", (json.dumps(state),))
            old = promotion.POLICY
            self.addCleanup(setattr, promotion, "POLICY", old)
            promotion.POLICY = self.root / ".jarvis/policy.json"
            with self.assertRaisesRegex(ValueError, "점유"):
                promotion.configure(db, state, self.task)
            state["environments"][0]["state"] = "failed"
            db.execute("update deployments set state=?", (json.dumps(state),))
            with self.assertRaisesRegex(ValueError, "재사용"):
                promotion.configure(db, state, self.task)
            state["candidate"]["rc"] = "2.1.0-rc.2"
            promotion.configure(db, state, self.task)


class RealBranches(unittest.TestCase):
    def test_worktrees_and_candidate(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        import release_ops
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            def run(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True, stderr=subprocess.PIPE).strip()
            run("init","-b","master")
            run("config","user.email","test@example.invalid")
            run("config","user.name","Jarvis")
            path = root / "apps/environments/staging"
            path.mkdir(parents=True)
            (path / "values.yaml").write_text("host: staging.example.invalid")
            prod = root / "apps/environments/seoul"
            prod.mkdir()
            (prod / "values.yaml").write_text(json.dumps({k: {"image": {"digest": "sha256:" + c*64}}
                                                          for k,c in [("web","c"),("api","d")]}))
            run("add","apps")
            run("commit","-m","test")
            run("branch","develop")
            run("tag","v1.0.0")
            run("remote","add","origin",str(root))
            (root/"policy.json").write_text(json.dumps(P))
            for n, branch in enumerate(["feature/KAN-1-ui","release/1.2.0","hotfix/KAN-2-api"]):
                cmd = [sys.executable, "-B", branches.__file__, "--policy", "policy.json",
                       "start",branch, f"work{n}"]
                if n == 2:
                    cmd += ["--deployed","v1.0.0"]
                subprocess.run(cmd, cwd=root, check=True, capture_output=True)
                self.assertEqual(run("-C",f"work{n}","branch","--show-current"),branch)
            for i in (1, 2):
                (root/f"work{i}"/"change").write_text("change")
                run("-C", f"work{i}", "add", "change")
                run("-C", f"work{i}", "commit", "-m", "[KAN-2] update")
            space = SimpleNamespace(root=root, members={k:"." for k in P["components"].values()})
            images = dict(web="sha256:"+"c"*64,api="sha256:"+"d"*64)
            rc = release_ops.make_candidate(space,P,"1.2.0",1,images,{})
            release_ops.verify_sources(space,P,rc)
            with self.assertRaisesRegex(ValueError,"병합"):
                release_ops.verify_sources(space,P,rc,production=True)
            with self.assertRaisesRegex(ValueError,"staging"):
                release_ops.check_staging(space,P,rc)
            fix = release_ops.make_candidate(space,P,"1.0.1",1,images,{"api":"hotfix/KAN-2-api"})
            release_ops.verify_sources(space,P,fix)
            self.assertEqual(fix["components"]["web"]["branch"],"master")
            run("-C","work1","commit","--allow-empty","-m","changed")
            with self.assertRaisesRegex(ValueError,"새 RC"):
                release_ops.verify_sources(space,P,rc)
