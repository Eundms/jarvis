"""Freeze changed source refs while retaining the actual deployed baseline."""
import json
from pathlib import Path
import re
import subprocess

from branches import VERSION, check, work
from workspace import git_at

SHA = r"[0-9a-f]{40}(?:[0-9a-f]{24})?"
DIGEST = r"sha256:(?!0{64}$)[0-9a-f]{64}"


def source(space, rules, name):
    return space.root / space.members[rules["components"][name]]


def heads(folder):
    rows = git_at(folder, "ls-remote", "--heads", "origin")
    return {name.removeprefix("refs/heads/"): sha for sha, name in
            (line.split() for line in rows.splitlines())}


def fetch(folder, *commits):
    git_at(folder, "fetch", "--no-tags", "origin", *sorted(set(commits)))


def tree(folder, sha):
    return git_at(folder, "rev-parse", sha + "^{tree}")


def preserves(folder, current, proposed):
    if current == proposed or tree(folder, current) == tree(folder, proposed):
        return True
    try:
        return git_at(folder, "merge-tree", "--write-tree", proposed, current) == tree(folder, proposed)
    except subprocess.CalledProcessError:
        return False


def qa_config(rules):
    envs = rules["environments"]
    check(isinstance(envs, list) and len(envs) == 2 and
          all(isinstance(n, str) and re.fullmatch("[a-z][a-z0-9-]*", n) for n in envs)
          and envs[0] != envs[1], "서로 다른 QA·운영 환경을 순서대로 지정하세요.")
    qa = rules.get("qa", {"provider": "gitops"})
    check(isinstance(qa, dict) and qa.get("provider") in {"gitops", "github-actions", "external"},
          "지원하지 않는 QA 방식입니다.")
    if qa["provider"] == "github-actions":
        check(rules.get("github") and qa.get("job") and qa.get("workflow"),
              "검증할 GitHub 저장소, workflow와 job이 필요합니다.")
    return qa


def values(folder, sha, env):
    raw = git_at(folder, "show", f"{sha}:apps/environments/{env}/values.yaml")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        try:
            import yaml
            return yaml.safe_load(raw)
        except ImportError as exc:
            raise ValueError("GitOps YAML 검증에 PyYAML이 필요합니다.") from exc
        except yaml.YAMLError as exc:
            raise ValueError("GitOps values 형식 오류") from exc


def baseline(space, rules, gitops):
    if not rules.get("deployment_record"):
        return {}
    check(rules["deployment_record"] == "seoul-release.json", "알 수 없는 배포 기록 형식")
    record = json.loads((space.root / ".jarvis/seoul-release.json").read_text())
    check(record["rolloutVerified"] is True and record["target"] == gitops,
          "GitOps 기준과 검증된 배포 기록이 다릅니다. 최신 배포 기록을 동기화하세요.")
    folder = source(space, rules, "gitops")
    fetch(folder, gitops)
    desired = values(folder, gitops, rules["environments"][1])
    result = {}
    for name in rules["components"].keys() - {"gitops"}:
        sha = record["sources"][name]
        image = desired[name]["image"]
        digest = image["digest"]
        check(re.fullmatch(SHA, sha) and re.fullmatch(DIGEST, digest)
              and record["targetImages"][name] == image["repository"] + "@" + digest,
              f"{name} 배포 기록과 운영 이미지 불일치")
        result[name] = dict(commit=sha, artifact=digest)
    return result


def plan(space, rules, version, fixes=None):
    check(re.fullmatch(VERSION, version), "제품 버전 형식 오류")
    qa_config(rules)
    fixes = fixes or {}
    prod, dev = rules["production"], rules["integration"]
    keys = rules["components"].keys() - {"gitops"}
    check(fixes.keys() <= keys, "알 수 없는 hotfix 대상")
    gitops = heads(source(space, rules, "gitops"))[prod]
    base = baseline(space, rules, gitops)
    result = dict(version=version, qa=rules["environments"][0], gitops=gitops,
                  changed={}, retained={}, blockers=[])
    for name in sorted(keys):
        folder = source(space, rules, name)
        refs = heads(folder)
        branch = fixes.get(name, prod) if fixes else "release/" + version
        if name in fixes:
            check(work(rules, branch)[0] == "hotfix" and branch in refs, "hotfix 분기 오류")
        master = refs[prod]
        live = base.get(name, {}).get("commit", master)
        tip = refs[branch] if branch in refs else refs[dev]
        fetch(folder, master, tip, live)
        if branch == prod or tree(folder, tip) in {tree(folder, master), tree(folder, live)}:
            result["retained"][name] = dict(branch=prod, base=master, commit=live,
                                             artifact=base.get(name, {}).get("artifact"))
            continue
        # A bootstrap PR may have been merged to both bases with different merge SHAs.
        history = git_at(folder, "log", "--format=%H %P%x09%s", master + ".." + tip)
        rows = [row.partition("\t") for row in history.splitlines()]
        new = {parents.split()[0] for parents, _, _ in rows}
        commits = "\n".join(subject for parents, _, subject in rows
                            if len(parents.split()) <= 2 or new.intersection(parents.split()[2:]))
        issues = sorted(set(re.findall(r"\b" + rules["project"] + r"-[1-9][0-9]*\b", commits)))
        result["changed"][name] = dict(branch=branch, commit=tip, base=master,
                                        deployed=live, create=branch not in refs, tickets=issues)
        if not all(preserves(folder, sha, tip) for sha in {master, live}):
            result["blockers"].append(f"{name}: 운영 변경 누락 또는 충돌 ({live[:12]})")
    if not result["changed"]:
        result["blockers"].append("출시할 변경이 없습니다.")
    return result


def cut(space, rules, version, execute):
    result = plan(space, rules, version)
    if execute:
        check(not result["blockers"], str(result["blockers"]))
        for name, item in result["changed"].items():
            if not item["create"]:
                continue
            folder = source(space, rules, name)
            check(heads(folder)[rules["integration"]] == item["commit"], "분기 직전 통합 브랜치 변경")
            repo = rules["github"][name]
            check(re.fullmatch(r"[\w.-]+/[\w.-]+", repo), "저장소 이름 오류")
            subprocess.run(["gh", "api", "-X", "POST", f"repos/{repo}/git/refs", "-f",
                            "ref=refs/heads/" + item["branch"], "-f", "sha=" + item["commit"],
                            "--silent"], check=True)
            check(heads(folder)[item["branch"]] == item["commit"], "분기 결과 불일치")
            item["created"] = True
    return result
