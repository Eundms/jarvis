import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared/skills/jarvis-workflow/scripts"))
import release_ops as ops
import release_finish as finish
import release_scope as scope

P = json.loads((ROOT/"examples/vvue/policy.json").read_text())


class Manager(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.space = SimpleNamespace(root=self.root, members={v:v for v in P["components"].values()})
        self.images = {"web":"sha256:"+"a"*64, "api":"sha256:"+"b"*64}
        self.record = {"sources":{}, "targetImages":{}, "rolloutVerified":True}
        desired = {}
        for name in ("web","api","gitops"):
            repo = scope.source(self.space,P,name)
            repo.mkdir()
            self.git(name,"init","-b","master")
            self.git(name,"config","user.email","test@example.invalid")
            self.git(name,"config","user.name","Tester")
            self.git(name,"remote","add","origin",str(repo))
            if name == "gitops":
                folder = repo / "apps/environments/seoul"
                folder.mkdir(parents=True)
                (folder/"values.yaml").write_text(json.dumps(desired))
            sha = self.commit(name,"initial")
            self.git(name,"branch","develop")
            if name == "gitops":
                self.record["target"] = sha
            else:
                self.record["sources"][name] = sha
                image = "registry/" + name
                self.record["targetImages"][name] = image + "@" + self.images[name]
                desired[name] = {"image":{"repository":image,"digest":self.images[name]}}
        (self.root/".jarvis").mkdir()
        self.save()

    def git(self,name,*args):
        return scope.git_at(scope.source(self.space,P,name),*args)

    def save(self):
        (self.root/".jarvis/seoul-release.json").write_text(json.dumps(self.record))

    def commit(self,name,file,subject="test"):
        repo = scope.source(self.space,P,name)
        (repo/file).write_text(file)
        self.git(name,"add",".")
        self.git(name,"commit","-m",subject)
        return self.git(name,"rev-parse","HEAD")

    def change(self,name):
        self.git(name,"switch","develop")
        self.commit(name,"feature","[KAN-10] content")
        self.git(name,"branch","release/1.0.0")

    def make(self,*names):
        return ops.make_candidate(self.space,P,"1.0.0",1,{n:"sha256:"+"d"*64 for n in names},{})

    def test_only_web(self):
        self.change("web")
        self.git("api","switch","develop")
        self.git("api","commit","--allow-empty","-m","empty merge")
        rc = self.make("web")
        self.assertEqual(rc["tickets"],["KAN-10"])
        self.assertEqual(rc["components"]["api"]["artifact"],self.images["api"])
        ops.verify_sources(self.space,P,rc)
        rc["components"]["api"]["artifact"]="sha256:"+"f"*64
        with self.assertRaisesRegex(ValueError,"운영 기준"):
            ops.verify_sources(self.space,P,rc)

    def test_only_api(self):
        self.change("api")
        rc = self.make("api")
        self.assertEqual(rc["components"]["web"]["branch"],"master")
        ops.verify_sources(self.space,P,rc)
        self.git("api","switch","master")
        self.git("api","merge","--ff-only","release/1.0.0")
        ops.verify_sources(self.space,P,rc,production=True)
        result = finish.finish(self.space,P,rc,False,False)
        self.assertEqual(list(result),["api"])
        self.assertEqual(result["api"]["backmerge"],[])

    def test_both(self):
        self.change("web")
        self.change("api")
        with self.assertRaises(ValueError):
            self.make("web")
        ops.verify_sources(self.space,P,self.make("api","web"))

    def test_no_release_for_equal_trees(self):
        with self.assertRaisesRegex(ValueError,"변경이 없"):
            self.make("web")
        self.git("web","switch","develop")
        self.commit("web","new")
        plan = scope.cut(self.space,P,"1.0.0",False)
        self.assertTrue(plan["changed"]["web"]["create"])
        self.assertNotIn("release/1.0.0",scope.heads(self.root/"frontend"))

    def test_missing_live_change(self):
        self.change("web")
        self.git("web","switch","-c","live","master")
        self.record["sources"]["web"]=self.commit("web","bucket")
        self.save()
        with self.assertRaisesRegex(ValueError,"운영 변경 누락"):
            self.make("web")

    def test_wrong_deployment_record(self):
        self.change("api")
        self.record["targetImages"]["web"]="unexpected"
        self.save()
        with self.assertRaisesRegex(ValueError,"이미지 불일치"):
            self.make("api")

    def test_qa_checks_pin_changed_sha(self):
        self.change("web")
        items = self.make("web")["components"]
        sha = items["web"]["commit"]
        job = dict(id=1,name=P["qa"]["job"],app={"slug":"github-actions"},head_sha=sha,
                   conclusion="success",html_url="https://github.com/job")
        run = dict(head_sha=sha,path=P["qa"]["workflow"],head_repository={"full_name":P["github"]["web"]},
                   head_branch="release/1.0.0",event="pull_request")
        def verify():
            with patch("subprocess.check_output",side_effect=[json.dumps(v) for v in
                       ({"check_runs":[job],"total_count":1},{"run_id":1},run)]):
                return ops.github_checks(P,items)
        self.assertEqual(list(verify()),["web"])
        run["head_branch"]="develop"
        with self.assertRaises(ValueError):
            verify()
        job["conclusion"]="failure"
        with self.assertRaises(ValueError):
            verify()

    def test_qa_policy(self):
        for env in (["ci","ci"],["ci"],["../bad","seoul"]):
            with self.assertRaises(ValueError):
                scope.qa_config(dict(P,environments=env))
        self.assertEqual(ops.check_staging(self.space,dict(P,qa={"provider":"external"}),{}),{})

    def test_jira_add_only(self):
        writes=[]
        def request(method,path,payload=None):
            if path.endswith("/versions"):
                return [dict(name="1.0.0",id="10",archived=False)]
            if method=="GET":
                return {"fields":{"project":{"key":"KAN"},"fixVersions":[{"id":"9"}]}}
            writes.append(payload)
        finish.sync_jira(request,"KAN","1.0.0",["KAN-10"],False)
        self.assertEqual(writes,[{"update":{"fixVersions":[{"add":{"id":"10"}}]}}])
        with self.assertRaises(ValueError):
            finish.sync_jira(request,"KAN","1.0.0",["KAN-10"],True)

    def test_hotfix_reuses_deployed_api_and_separate_qa(self):
        self.git("web","switch","-c","hotfix/KAN-40-repair")
        self.commit("web","fix","[KAN-40] fix")
        rules = dict(P, environments=["lab","seoul"],qa={"provider":"external"})
        candidate = ops.make_candidate(self.space,rules,"1.0.1",1,{"web":"sha256:"+"c"*64},
                                       {"web":"hotfix/KAN-40-repair"})
        self.assertEqual(candidate["tickets"],["KAN-40"])
        ops.verify_sources(self.space,rules,candidate)
        self.assertEqual(ops.check_staging(self.space,rules,candidate),{})

    def test_custom_gitops_qa(self):
        self.change("web")
        rc = self.make("web")
        self.git("gitops","switch","master")
        folder = self.root/"gitops/apps/environments/preview"
        folder.mkdir()
        (folder/"values.yaml").write_text(json.dumps({
            name: {"image":{"repository":"registry/"+name}} for name in ("web","api")}))
        rc["components"]["gitops"]["commit"]=self.commit("gitops","preview")
        rules = dict(P, environments=["preview","seoul"],qa={"provider":"gitops"})
        self.assertEqual(ops.check_staging(self.space,rules,rc),{})

    def test_qa_checks_cannot_be_swapped_after_approval(self):
        import promotion
        import workspace
        self.change("web")
        state = {"candidate":self.make("web"),"policy":P,"qa_checks":{"web":"old"},
                 "environments":[{"state":"verified"},{"state":"approved"}]}
        with patch.object(promotion,"policy",return_value=P), patch.object(workspace,"current",return_value=self.space), \
             patch.object(ops,"check_staging",return_value={"web":"new"}):
            with self.assertRaisesRegex(ValueError,"CI 검증 실행 변경"):
                promotion.guard(state,1,dict(action="approve"))

    def test_post_release_reuses_existing_tag(self):
        self.change("api")
        rc = self.make("api")
        self.git("api","switch","master")
        self.git("api","merge","--ff-only","release/1.0.0")
        self.git("api","tag","v1.0.0")
        with patch.object(finish,"gh",return_value='[[{"tag_name":"v1.0.0"}]]') as gh:
            report = finish.finish(self.space,P,rc,True,False)
            self.assertEqual(report["api"]["cleanup"],"retained")
            self.assertEqual(gh.call_count,1)
            self.assertIn("--paginate",gh.call_args.args)
