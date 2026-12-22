"""Explicit, replayable post-release operations. No branch protection changes."""
import base64
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlencode

from branches import check, policy, release
from release_scope import fetch, heads, preserves, source, tree
from workspace import git_at


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def finish(space, rules, candidate, execute, cleanup):
    prod = rules["production"]
    tag = "v" + candidate["product_version"]
    reports = {}
    for name, item in candidate["components"].items():
        if name == "gitops" or item["branch"] == prod:
            continue
        repo = rules["github"][name]
        check(re.fullmatch(r"[\w.-]+/[\w.-]+", repo), "저장소 이름 오류")
        folder = source(space, rules, name)
        refs = heads(folder)
        sha = refs[prod]
        fetch(folder, sha)
        check(tree(folder, sha) == tree(folder, item["commit"]), "출시 이후 운영 브랜치 변경")
        tags = git_at(folder, "ls-remote", "origin", "refs/tags/" + tag)
        check(not tags or tags.split()[0] == sha, "기존 태그 이동 금지")
        targets = [rules["integration"]]
        if item["branch"].startswith("hotfix/"):
            targets.extend(b for b in refs if release(b))
        pending = []
        for target in targets:
            fetch(folder, refs[target])
            if not preserves(folder, sha, refs[target]):
                pending.append(target)
        report = dict(tag=tag, commit=sha, backmerge=pending, cleanup="retained")
        reports[name] = report
        if not execute:
            continue
        if not tags:
            gh("api", "-X", "POST", f"repos/{repo}/git/refs", "-f", "ref=refs/tags/" + tag, "-f", "sha=" + sha)
        check(git_at(folder, "ls-remote", "origin", "refs/tags/" + tag).split()[0] == sha, "태그 확인 실패")
        published = json.loads(gh("api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"))
        if not any(r["tag_name"] == tag for page in published for r in page):
            gh("release", "create", tag, "-R", repo, "--verify-tag", "--generate-notes", "--title", tag)
        for target in pending:
            prs = gh("pr", "list", "-R", repo, "--base", target, "--head", prod, "--json", "number")
            if not json.loads(prs):
                gh("pr", "create", "-R", repo, "--head", prod, "--base", target,
                   "--title", f"{tag} 운영 수정 반영", "--body", f"Release {tag} ({sha})")
        if cleanup and not pending and release(item["branch"]):
            # The server and existing hooks have final authority. Never change a ruleset.
            full = "refs/heads/" + item["branch"]
            result = subprocess.run(["git", "-C", folder, "push", "--force-with-lease=" + full + ":" +
                                     item["commit"], "origin", ":" + full], capture_output=True)
            report["cleanup"] = "blocked" if result.returncode else "deleted"
    return reports


def jira_client(project):
    config = json.loads(Path(".jarvis/config.json").read_text())
    site = config["site_url"].rstrip("/")
    check(config["project_key"] == project and re.fullmatch(r"https://[a-z0-9-]+\.atlassian\.net", site),
          "Jira 프로젝트와 사이트 확인 필요")
    email, token = os.getenv("JARVIS_JIRA_EMAIL"), os.getenv("JARVIS_JIRA_API_TOKEN")
    check(email and token, "Jira API 인증 필요")
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()

    def request(method, path, payload=None):
        conn = HTTPSConnection(site[8:], timeout=20)
        try:
            conn.request(method, "/rest/api/3/" + path, json.dumps(payload) if payload else None,
                         {"Authorization": "Basic " + auth, "Content-Type": "application/json"})
            response = conn.getresponse()
            check(200 <= response.status < 300, f"Jira 요청 실패 HTTP {response.status}")
            return json.loads(response.read() or b"{}")
        except HTTPException as exc:
            raise ValueError("Jira 응답 오류") from exc
        finally:
            conn.close()
    return request


def sync_jira(request, project, version, tickets, publish):
    check(tickets and all(re.fullmatch(project + r"-[1-9]\d*", k) for k in tickets), "릴리즈 티켓 확인 필요")
    versions = request("GET", f"project/{project}/versions")
    matches = [v for v in versions if v["name"] == version]
    check(len(matches) <= 1 and not any(v["archived"] for v in matches), "버전 충돌 또는 보관 상태")
    check(matches or not publish, "먼저 버전과 티켓을 연결하세요.")
    issues = {key: request("GET", f"issue/{key}?fields=fixVersions,status,project")["fields"] for key in tickets}
    check(all(i["project"]["key"] == project for i in issues.values()), "다른 프로젝트 이슈")
    if not matches:
        pid = int(request("GET", "project/" + project)["id"])
        matches.append(request("POST", "version", {"name": version, "project": project, "projectId": pid}))
    entry = matches[0]
    vid = str(int(entry["id"]))
    missing = [key for key, i in issues.items() if not any(str(v["id"]) == vid for v in i["fixVersions"])]
    if publish:
        check(not missing and all(i["status"]["statusCategory"]["key"] == "done" for i in issues.values()),
              "버전 연결 또는 완료 상태 확인 필요")
        query = urlencode({"jql": f"project = {project} AND fixVersion = {vid}", "fields": "key", "maxResults": 100})
        linked = request("GET", "search/jql?" + query)
        check(not linked.get("nextPageToken") and {i["key"] for i in linked["issues"]} == set(tickets),
              "Jira 버전 범위와 릴리즈 불일치")
        if not entry.get("released"):
            request("PUT", "version/" + vid, {"released": True})
    else:
        check(not entry.get("released"), "이미 출시된 버전")
        for key in missing:
            request("PUT", "issue/" + key, {"update": {"fixVersions": [{"add": {"id": vid}}]}})
    return dict(version=version, id=vid, tickets=tickets, released=publish)


def manage(db, space, args):
    from deployment import checked_release, stale
    from release_ops import verify_sources
    rules = policy(".jarvis/policy.json")
    row = db.execute("SELECT state FROM deployments WHERE job=?", (args.job,)).fetchone()
    check(row, "배포 계획이 없습니다.")
    state = json.loads(row[0])
    job = checked_release(db, args.job)
    candidate = state["candidate"]
    check(state.get("policy") == rules and not stale(state) and job["candidate"] == candidate
          and job["version"] == state["version"], "릴리즈 기준 변경")
    complete = all(s["state"] == "verified" for s in state["environments"])
    if args.command == "finish" or args.release:
        check(complete, "실제 운영 배포 확인 후에만 종료할 수 있습니다.")
        verify_sources(space, rules, candidate, production=True, applied=True)
    else:
        check(all(s["state"] in {"pending", "approved", "deploying", "awaiting_qa", "verified"}
                  for s in state["environments"]), "종료된 배포 계획")
        verify_sources(space, rules, candidate, production=complete, applied=complete)
    if args.command == "finish":
        return finish(space, rules, candidate, args.execute, args.cleanup)
    tickets = candidate["tickets"]
    version = candidate["product_version"]
    if not args.execute:
        return dict(version=version, tickets=tickets, release=args.release, dry_run=True)
    return sync_jira(jira_client(rules["project"]), rules["project"], version, tickets, args.release)
