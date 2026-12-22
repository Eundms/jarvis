"""Shared branch rules for worktrees, Git hooks and PR checks."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"


def git(*args):
    return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def policy(path):
    data = json.loads(Path(path).read_text())
    check(re.fullmatch("[A-Z][A-Z0-9_]*", data["project"]), "Jira 프로젝트 키 오류")
    for key in ("production", "integration"):
        check(re.fullmatch("[a-z][a-z0-9-]*", data[key]), "기준 브랜치 이름 오류")
    check(data["production"] != data["integration"], "기준 브랜치 중복")
    return data


def release(name):
    return re.fullmatch("release/" + VERSION, name) is not None


def work(p, name):
    match = re.fullmatch(r"(feature|bugfix|release-fix|hotfix)/(" + p["project"] +
                         r"-[1-9][0-9]*)-[a-z0-9]+(?:-[a-z0-9]+)*", name)
    check(match, f"작업 브랜치가 필요합니다: feature/{p['project']}-123-login")
    return match.groups()


def route(p, head, base):
    prod, dev = p["production"], p["integration"]
    if head == prod:
        valid = base == dev or release(base)
    elif release(head):
        valid = base == prod
    else:
        kind, _ = work(p, head)
        valid = {"feature": base == dev, "bugfix": base == dev,
                 "hotfix": base == prod, "release-fix": release(base)}[kind]
    check(valid, f"허용되지 않은 PR: {head} → {base}")


def ancestor(base, tip):
    git("merge-base", "--is-ancestor", base, tip)


def start(p, name, folder, base=None, deployed=None):
    if release(name):
        check(not base and not deployed, "릴리즈는 통합 브랜치에서만 분기합니다.")
        ref = "refs/heads/" + p["integration"]
    else:
        kind, _ = work(p, name)
        base = base or (p["production"] if kind == "hotfix" else p["integration"])
        route(p, name, base)
        ref = "refs/heads/" + base
        if kind == "hotfix":
            check(deployed and re.fullmatch("v" + VERSION, deployed), "운영에 배포된 태그가 필요합니다.")
            ref = "refs/tags/" + deployed
        else:
            check(not deployed, "hotfix에만 운영 태그를 사용하세요.")
    git("fetch", "--no-tags", "origin", ref)
    sha = git("rev-parse", "FETCH_HEAD^{commit}")
    if deployed:
        check(sha == git("ls-remote", "--exit-code", "origin", "refs/heads/" + p["production"]).split()[0],
              "운영 태그와 운영 브랜치가 다릅니다. 실제 배포 이력을 확인하세요.")
    git("worktree", "add", "-b", name, "--", folder, sha)
    # The checkout-local hook chain is scoped to the original Git directory.
    hooks = git("rev-parse", "--path-format=absolute", "--git-path", "hooks")
    linked = git("-C", folder, "rev-parse", "--absolute-git-dir")
    if Path(hooks).parent.name == "jarvis-gitleaks":
        git("config", "--local", "--add", f"includeIf.gitdir:{linked}.path", str(Path(hooks).parent / "config"))
        check(git("-C", folder, "rev-parse", "--path-format=absolute", "--git-path", "hooks") == hooks,
              "새 worktree에 보안 훅이 연결되지 않았습니다.")
    return sha


def hook(p, event, args, updates):
    if event != "pre-push":
        _, ticket = work(p, git("branch", "--show-current"))
        if event == "commit-msg":
            check(Path(args[0]).read_text().startswith(f"[{ticket}] "), "브랜치와 커밋 티켓이 다릅니다.")
        return
    for line in updates.splitlines():
        local, tip, remote, old = line.split()
        check(remote.startswith("refs/heads/") and local == remote and tip.strip("0"),
              "동일 이름의 브랜치만 push할 수 있습니다. 태그는 출시 절차를 사용하세요.")
        name = remote.removeprefix("refs/heads/")
        if release(name):
            check(not old.strip("0") and tip == git("ls-remote", "--exit-code", args[1],
                  "refs/heads/" + p["integration"]).split()[0], "통합 브랜치에서 새 릴리즈만 생성할 수 있습니다.")
        else:
            work(p, name)
            if old.strip("0"):
                ancestor(old, tip)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", default=".jarvis/policy.json")
    sub = parser.add_subparsers(dest="command", required=True)
    pr = sub.add_parser("pr")
    pr.add_argument("head")
    pr.add_argument("base")
    new = sub.add_parser("start")
    new.add_argument("name")
    new.add_argument("folder")
    new.add_argument("--base")
    new.add_argument("--deployed")
    args = parser.parse_args()
    try:
        p = policy(args.policy)
        if args.command == "pr":
            route(p, args.head, args.base)
        else:
            print(start(p, args.name, args.folder, args.base, args.deployed))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.error(str(error) if isinstance(error, ValueError) else "브랜치와 Git 기준점을 확인하세요.")
