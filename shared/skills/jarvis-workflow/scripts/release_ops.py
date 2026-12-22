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


def source(space, rules, name):
    return space.root / space.members[rules["components"][name]]


def ref(folder, branch):
    row = workspace.git_at(folder, "ls-remote", "--exit-code", "origin", "refs/heads/" + branch)
    return row.split()[0]


def make_candidate(space, rules, version, number, images, fixes):
    check(re.fullmatch(VERSION, version) and number > 0, "버전과 RC 번호 오류")
    items = {}
    check(images.keys() == rules["components"].keys() - {"gitops"} and fixes.keys() <= images.keys(),
          "릴리즈 이미지 또는 hotfix 대상 오류")
    for name in rules["components"]:
        folder = source(space, rules, name)
        if name == "gitops":
            sha = ref(folder, rules["production"])
            items[name] = dict(commit=sha, artifact="git:" + sha)
            continue
        branch = "release/" + version
        if fixes:
            branch = fixes.get(name, rules["production"])
            if name in fixes:
                check(work(rules, branch)[0] == "hotfix", "hotfix 브랜치가 필요합니다.")
        items[name] = dict(commit=ref(folder, branch), artifact=images[name], branch=branch)
    result = dict(product_version=version, rc=f"{version}-rc.{number}", components=items)
    validate_candidate(result)
    return result


def verify_sources(space, rules, candidate, production=False):
    items = candidate["components"]
    check(items.keys() == rules["components"].keys(), "필수 구성 요소 누락")
    prod = rules["production"]
    kinds = set()
    for name, item in items.items():
        if name == "gitops":
            continue
        branch = item["branch"]
        if branch == prod:
            kinds.add("unchanged")
        elif branch == "release/" + candidate["product_version"]:
            kinds.add("release")
        else:
            check(work(rules, branch)[0] == "hotfix", "릴리즈 버전과 분기점 불일치")
            kinds.add("hotfix")
        folder = source(space, rules, name)
        check(ref(folder, branch) == item["commit"], f"{name} 후보 변경, 새 RC와 QA 필요")
        if production or branch != prod:
            # Never promote a release which has lost an intervening production fix.
            workspace.git_at(folder, "fetch", "--no-tags", "origin", "refs/heads/" + prod,
                             "refs/heads/" + branch)
            deployed = ref(folder, prod)
            if production:
                check(workspace.git_at(folder, "rev-parse", deployed + "^{tree}") ==
                      workspace.git_at(folder, "rev-parse", item["commit"] + "^{tree}"),
                      f"{name} 운영 병합 결과와 QA 코드가 다릅니다.")
            else:
                # Separate policy bootstrap merges can have identical trees and distinct parents.
                merged = workspace.git_at(folder, "merge-tree", "--write-tree", item["commit"], deployed)
                check(merged == workspace.git_at(folder, "rev-parse", item["commit"] + "^{tree}"),
                      f"{name} 운영 변경을 먼저 반영하세요.")
    check(kinds in ({"release"}, {"hotfix"}, {"hotfix", "unchanged"}), "잘못된 릴리즈 구성")


def check_staging(space, rules, candidate):
    folder = source(space, rules, "gitops")
    sha = candidate["components"]["gitops"]["commit"]
    workspace.git_at(folder, "fetch", "--no-tags", "origin", sha)
    values = workspace.git_at(folder, "show", sha + ":apps/environments/staging/values.yaml")
    check(".invalid" not in values and values.count("repository:") >= 2, "Staging 도메인과 이미지 저장소를 먼저 설정하세요.")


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
    check(first["state"] == "verified" and last["state"] == "approved", "Staging QA와 운영 승인 필요")
    candidate = state["candidate"]
    verify_sources(space, rules, candidate)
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
                            "-f", "state=success", "-f", "description=" + candidate["rc"],
                            "--silent"], check=True)
    return dict(rc=candidate["rc"], published=execute, targets=targets)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("candidate")
    make.add_argument("version")
    make.add_argument("number", type=int)
    make.add_argument("--image", action="append", required=True, metavar="NAME=sha256:...")
    make.add_argument("--hotfix", action="append", default=[], metavar="NAME=hotfix/...")
    status = commands.add_parser("publish-qa")
    status.add_argument("job")
    status.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    try:
        space = workspace.enter()
        check(space, "등록된 워크스페이스에서 실행하세요.")
        if args.command == "candidate":
            result = make_candidate(space, policy(".jarvis/policy.json"), args.version, args.number,
                                    dict(x.split("=", 1) for x in args.image),
                                    dict(x.split("=", 1) for x in args.hotfix))
        else:
            with database() as db:
                db.execute("BEGIN IMMEDIATE")
                result = publish(db, space, args.job, args.execute)
        print(json.dumps(result))
    except (ValueError, KeyError, OSError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "저장소·배포 상태와 접근 권한을 확인하세요.")


if __name__ == "__main__":
    main()
