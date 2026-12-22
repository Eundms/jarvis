"""Run on the trusted Jarvis host with an isolated GitOps clone and registry credentials."""
import argparse
import json
import re
from pathlib import Path
import subprocess
import tempfile

import yaml


def run(*cmd, cwd=None):
    return subprocess.check_output(cmd, cwd=cwd, text=True).strip()


def prepare(repo, manifest, policy):
    components = manifest["candidate"]["components"]
    base = components["gitops"]["commit"]
    if run("git", "status", "--porcelain", cwd=repo) or run("git", "rev-parse", "HEAD", cwd=repo) != base:
        raise ValueError("승인한 GitOps 기준의 깨끗한 전용 복제본을 사용하세요.")
    target = manifest["environment"]
    qa, prod = policy["environments"]
    registry_qa = policy.get("qa", {}).get("provider", "gitops") == "gitops"
    if target != prod and not (registry_qa and target == qa):
        raise ValueError("CI 및 외부 QA에는 GitOps 이미지를 복사하지 않습니다.")
    origin = qa if target == prod and registry_qa else policy.get("image_source", "local")
    for env in (target, origin):
        if not re.fullmatch("[a-z][a-z0-9-]*", env):
            raise ValueError("환경 이름 오류")
    def values(env):
        return repo / "apps" / "environments" / env / "values.yaml"
    production = yaml.safe_load(values(prod).read_text())
    previous = yaml.safe_load(values(origin).read_text())
    desired = yaml.safe_load(values(target).read_text())
    refs = []
    for key in ("web", "api"):
        if components[key]["branch"] == policy["production"]:
            if production[key]["image"]["digest"] != components[key]["artifact"]:
                raise ValueError("유지할 운영 이미지가 변경됐습니다.")
            if target == prod:
                continue
            src = production[key]["image"]["repository"]
        else:
            src = previous[key]["image"]["repository"]
        dest = desired[key]["image"]["repository"]
        digest = components[key]["artifact"]
        if any(".invalid" in r or "/" not in r or r.startswith("-") for r in (src, dest)):
            raise ValueError("Harbor 주소를 확인하세요.")
        ref = src + "@" + digest
        revision = run("regctl", "image", "inspect", ref, "--format",
                       '{{ index .Config.Labels "org.opencontainers.image.revision" }}')
        if revision != components[key]["commit"] or run("regctl", "image", "digest", ref) != digest:
            raise ValueError("빌드 소스 또는 다이제스트 불일치")
        refs.append((ref, dest + ":promote-" + digest.split(":")[1], digest))
        desired[key]["image"] = dict(repository=dest, digest=digest)
    if not refs:
        raise ValueError("승격할 이미지가 없습니다.")
    rendered = yaml.safe_dump(desired, sort_keys=False)
    with tempfile.NamedTemporaryFile(mode="w") as f:
        f.write(rendered)
        f.flush()
        run("helm", "lint", "--strict", repo / "apps/charts/vvue-app", "-f", f.name)
    return refs, values(target), rendered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("job")
    parser.add_argument("rev", type=int)
    parser.add_argument("observed", type=Path)
    parser.add_argument("gitops", type=Path)
    args = parser.parse_args()
    payload = args.observed.read_bytes()
    event = json.loads(payload)
    policy = json.loads(Path(".jarvis/policy.json").read_text())
    refs, target, rendered = prepare(args.gitops.resolve(), event, policy)
    with tempfile.NamedTemporaryFile() as f:
        f.write(payload)
        f.flush()
        state = json.loads(run("python3", "-B", ".agents/skills/jarvis-workflow/scripts/deployment.py",
                               "begin", args.job, "--rev", str(args.rev), f.name))
    if state["policy"] != policy or state["history"][-1]["candidate"] != event["candidate"] or state["history"][-1]["state"] != "deploying":
        raise ValueError("승격 상태 불일치")
    for source, dest, digest in refs:
        run("regctl", "image", "copy", source, dest)
        if run("regctl", "image", "digest", dest) != digest:
            raise ValueError("대상 레지스트리 다이제스트 불일치")
    target.write_text(rendered)
    print(f"승격 준비 완료. GitOps 변경 검토 필요: {target}")


if __name__ == "__main__":
    main()
