"""Bind a workspace RC to source refs and publish its approved GitHub status."""
import argparse
import json
import re
import sqlite3
import subprocess

import workspace
from activities import validate_candidate
from branches import VERSION, check, policy, work
from project import database
from release_scope import (baseline, cut, fetch, heads, plan, preserves, qa_config,
                           source, tree, values)


def make_candidate(space, rules, version, number, images, fixes):
    check(number > 0, "RC 번호 오류")
    scope = plan(space, rules, version, fixes)
    check(not scope["blockers"], " / ".join(scope["blockers"]))
    sha = scope["gitops"]
    items = {"gitops": dict(commit=sha, artifact="git:" + sha)}
    check(scope["changed"].keys() <= images.keys() <= rules["components"].keys() - {"gitops"},
          "변경 저장소의 이미지 다이제스트가 필요합니다.")
    for name, item in scope["changed"].items():
        check(not item["create"], f"{name} 릴리즈 브랜치를 먼저 생성하세요.")
        items[name] = dict(commit=item["commit"], artifact=images[name], branch=item["branch"],
                           base=item["base"], deployed=item["deployed"])
    for name, item in scope["retained"].items():
        if not item["artifact"]:
            folder = source(space, rules, "gitops")
            fetch(folder, sha)
            item["artifact"] = values(folder, sha, rules["environments"][1])[name]["image"]["digest"]
        check(name not in images or images[name] == item["artifact"], f"{name} 운영 이미지 교체 금지")
        items[name] = item
    tickets = sorted({key for item in scope["changed"].values() for key in item["tickets"]})
    result = dict(product_version=version, rc=f"{version}-rc.{number}", components=items, tickets=tickets)
    validate_candidate(result)
    return result


def verify_sources(space, rules, candidate, production=False, applied=False):
    validate_candidate(candidate)
    items = candidate["components"]
    check(items.keys() == rules["components"].keys(), "필수 구성 요소 누락")
    prod = rules["production"]
    ops = source(space, rules, "gitops")
    sha = items["gitops"]["commit"]
    current = heads(ops)[prod]
    check(current == sha or applied, "운영 GitOps 기준 변경, 새 RC 필요")
    base = baseline(space, rules, sha)
    if applied:
        fetch(ops, current)
        actual = values(ops, current, rules["environments"][1])
        check(all(actual[k]["image"]["digest"] == item["artifact"] for k, item in items.items()
                  if k != "gitops"), "GitOps 운영 이미지가 승인 후보와 다릅니다.")
    kinds = set()
    for name, item in items.items():
        if name == "gitops":
            continue
        branch = item["branch"]
        folder = source(space, rules, name)
        refs = heads(folder)
        master = refs[prod]
        if branch == prod:
            check(master == item["base"], f"{name} 운영 브랜치 변경")
            if name in base:
                expected = base[name]
            else:
                fetch(ops, sha)
                digest = values(ops, sha, rules["environments"][1])[name]["image"]["digest"]
                expected = dict(commit=master, artifact=digest)
            check(expected.items() <= item.items(), f"{name} 운영 기준 불일치")
            continue
        if branch == "release/" + candidate["product_version"]:
            kinds.add("release")
        else:
            check(work(rules, branch)[0] == "hotfix", "릴리즈 버전과 분기점 불일치")
            kinds.add("hotfix")
        check(refs.get(branch) == item["commit"], f"{name} 후보 변경, 새 RC와 QA 필요")
        live = base.get(name, {}).get("commit", item["base"])
        check(live == item["deployed"], "운영 소스 기준 변경")
        fetch(folder, master, item["commit"], live)
        if production:
            check(tree(folder, master) == tree(folder, item["commit"]),
                  f"{name} 운영 병합 결과와 QA 코드가 다릅니다.")
        else:
            check(master == item["base"] and tree(folder, master) != tree(folder, item["commit"])
                  and all(preserves(folder, x, item["commit"]) for x in {master, live}),
                  f"{name} 운영 변경을 먼저 반영하세요.")
    check(len(kinds) == 1, "릴리즈와 핫픽스 혼합 또는 전체 미변경")


def github_checks(rules, items):
    qa = qa_config(rules)
    results = {}
    for name, item in items.items():
        if name == "gitops" or item["branch"] == rules["production"]:
            continue
        repo = rules["github"][name]
        check(re.fullmatch(r"[\w.-]+/[\w.-]+", repo), "저장소 이름 오류")

        def get(path):
            return json.loads(subprocess.check_output(["gh", "api", f"repos/{repo}/{path}"]))
        page = get(f"commits/{item['commit']}/check-runs?per_page=100")
        runs = page["check_runs"]
        check(len(runs) == page["total_count"], "CI 검사 목록이 불완전합니다.")
        jobs = [r for r in runs if r["name"] == qa["job"] and r["app"]["slug"] == "github-actions"]
        check(jobs, f"{name} QA 검사 누락")
        job = max(jobs, key=lambda r:r["id"])
        check(job["conclusion"] == "success" and job["head_sha"] == item["commit"],
              f"{name} 최신 회귀 검사 실패 또는 진행 중")
        run = get("actions/runs/" + str(get("actions/jobs/" + str(job["id"]))["run_id"]))
        check(run["head_sha"] == item["commit"] and run["path"] == qa["workflow"]
              and run["head_repository"]["full_name"] == repo and run["head_branch"] == item["branch"]
              and run["event"] == "pull_request",
              f"{name} QA 워크플로 또는 브랜치가 다릅니다.")
        results[name] = job["html_url"]
    check(results, "QA 대상이 없습니다.")
    return results


def check_staging(space, rules, candidate):
    qa = qa_config(rules)
    if qa["provider"] == "github-actions":
        return github_checks(rules, candidate["components"])
    if qa["provider"] == "external":
        return {}
    folder = source(space, rules, "gitops")
    sha = candidate["components"]["gitops"]["commit"]
    fetch(folder, sha)
    env = rules["environments"][0]
    config = values(folder, sha, env)
    check(".invalid" not in json.dumps(config) and all(config.get(k, {}).get("image", {}).get("repository")
          for k in rules["components"].keys() - {"gitops"}), f"QA 환경 {env} 주소와 저장소 설정 필요")
    return {}


def publish(db, space, job, execute):
    from deployment import checked_release, stale
    row = db.execute("SELECT state FROM deployments WHERE job=?", (job,)).fetchone()
    check(row, "배포 계획이 없습니다.")
    state = json.loads(row[0])
    release = checked_release(db, job)
    rules = policy(".jarvis/policy.json")
    check(state.get("policy") == rules and not stale(state) and release["version"] == state["version"]
          and release["candidate"] == state["candidate"], "만료된 릴리즈")
    first, last = state["environments"]
    check(first["state"] == "verified" and last["state"] == "approved", "선택한 환경의 QA와 운영 승인 필요")
    candidate = state["candidate"]
    verify_sources(space, rules, candidate)
    check(check_staging(space, rules, candidate) == state.get("qa_checks", {}), "승인 이후 CI 검사가 변경됐습니다.")
    targets = []
    for name, item in candidate["components"].items():
        if name == "gitops" or item["branch"] == rules["production"]:
            continue
        repo = rules["github"][name]
        check(re.fullmatch(r"[\w.-]+/[\w.-]+", repo), "저장소 이름 오류")
        targets.append(f"repos/{repo}/statuses/{item['commit']}")
    if execute:
        for endpoint in targets:
            subprocess.run(["gh", "api", "-X", "POST", endpoint, "-f", "context=Jarvis/staging-qa",
                            "-f", "state=success", "-f", "description=" + rules["environments"][0] + " / " + candidate["rc"],
                            "--silent"], check=True)
    return dict(rc=candidate["rc"], published=execute, targets=targets)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for action in ("plan", "cut", "check-qa"):
        sub = commands.add_parser(action)
        sub.add_argument("version")
        if action == "cut":
            sub.add_argument("--execute", action="store_true")
    make = commands.add_parser("candidate")
    make.add_argument("version")
    make.add_argument("number", type=int)
    make.add_argument("--image", action="append", required=True, metavar="NAME=sha256:...")
    make.add_argument("--hotfix", action="append", default=[], metavar="NAME=hotfix/...")
    finish = commands.add_parser("finish")
    finish.add_argument("job")
    finish.add_argument("--execute", action="store_true")
    finish.add_argument("--cleanup", action="store_true")
    jira = commands.add_parser("jira")
    jira.add_argument("job")
    jira.add_argument("--execute", action="store_true")
    jira.add_argument("--release", action="store_true")
    status = commands.add_parser("publish-qa")
    status.add_argument("job")
    status.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        space = workspace.enter()
        check(space, "등록된 워크스페이스에서 실행하세요.")
        if args.command == "check-qa":
            rules = policy(".jarvis/policy.json")
            scope = plan(space, rules, args.version)
            check(qa_config(rules)["provider"] == "github-actions", "GitHub Actions QA 전용 조회입니다.")
            result = dict(environment=scope["qa"], checks=github_checks(rules, scope["changed"]),
                          blockers=scope["blockers"], approved=False)
        elif args.command in ("plan", "cut"):
            result = cut(space, policy(".jarvis/policy.json"), args.version, getattr(args, "execute", False))
        elif args.command == "candidate":
            result = make_candidate(space, policy(".jarvis/policy.json"), args.version, args.number,
                                    dict(x.split("=", 1) for x in args.image),
                                    dict(x.split("=", 1) for x in args.hotfix))
        else:
            with database() as db:
                db.execute("BEGIN IMMEDIATE")
                if args.command == "publish-qa":
                    result = publish(db, space, args.job, args.execute)
                else:
                    from release_finish import manage
                    result = manage(db, space, args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "저장소·배포 상태와 접근 권한을 확인하세요.")


if __name__ == "__main__":
    main()
