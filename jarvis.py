#!/usr/bin/env python3
"""Install the Jarvis project workflow."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from urllib.parse import urlsplit
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile


def collect_files(source: Path, flow: str | None) -> dict[Path, Path]:
    flows = {p.name: p for p in (source / "flows").iterdir() if (p / "skills").is_dir()}
    if flow is not None and flow not in flows:
        raise ValueError(f"알 수 없는 플로우 {flow!r}. 사용 가능: {', '.join(sorted(flows))}")
    selected = [flows[flow]] if flow is not None else sorted(flows.values())
    roots = [source / "shared", *selected]
    files = {}
    owners = {}

    for root in roots:
        for manifest in sorted((root / "skills").glob("*/SKILL.md")):
            skill = manifest.parent
            if skill.name in owners:
                raise ValueError(f"중복 스킬 {skill.name}: {owners[skill.name]}, {root}")
            owners[skill.name] = root
            for entry in sorted(skill.rglob("*")):
                if entry.is_file() and "__pycache__" not in entry.parts and entry.suffix != ".pyc":
                    for agent in (".agents", ".claude"):
                        target = Path(agent) / "skills" / skill.name / entry.relative_to(skill)
                        files[target] = entry

    for root in selected:
        project_files = root / "project"
        for entry in sorted(project_files.rglob("*")):
            if entry.is_file():
                target = entry.relative_to(project_files)
                if target in files or target in (CONFIG, MANIFEST):
                    raise ValueError(f"플로우 설치 경로 중복: {target}")
                files[target] = entry
    return files


CONFIG = Path(".jarvis/config.json")
MANIFEST = Path(".jarvis/installed.json")
CLIENTS = (".agents", ".claude")


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def check_directory(project, relative):
    for part in [*reversed(relative.parents), relative]:
        parent = project / part
        if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
            raise ValueError(f"설치 경로 충돌: {part}")
    return project / relative


def check_path(project, relative):
    check_directory(project, relative.parent)
    target = project / relative
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"일반 파일이 필요합니다: {relative}")
    return target


def read_manifest(project):
    path = check_path(project, MANIFEST)
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ValueError(f"설치 기록을 확인하세요: {MANIFEST}")
    return data


def installed_skills(project, client):
    root = check_directory(project, Path(client) / "skills")
    return {p.parent.name for p in root.glob("*/SKILL.md") if p.is_file()}


def installed_files(source, project, flow=None):
    available = collect_files(source, None)
    skills = set.union(*(installed_skills(project, c) for c in CLIENTS))
    tracked = read_manifest(project)
    files = {}
    for root in sorted((source / "flows").iterdir()):
        if not (root / "skills").is_dir() or (flow and root.name != flow):
            continue
        name = f"jarvis-{root.name}-workflow"
        if name in skills or f".agents/skills/{name}/SKILL.md" in tracked:
            files.update(collect_files(source, root.name))
    if not files:
        raise ValueError("설치된 플로우가 없습니다. init으로 설치하세요.")
    return {key: available[key] for key in files}


def write_file(target, data, executable, replacing):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            if executable:
                os.fchmod(stream.fileno(), 0o700)
            if replacing:
                os.replace(temp, target)
            else:
                target.hardlink_to(temp)
        finally:
            temp.unlink(missing_ok=True)


def install(source: Path, project: Path, flow: str | None = None, *, update=False):
    files = installed_files(source, project, flow) if update else collect_files(source, flow)
    tracked = read_manifest(project)
    # Before installed.json existed, only known release files may be replaced.
    baseline = source / "legacy-0cbb737.json"
    legacy = json.loads(baseline.read_text()) if update and baseline.exists() else {}
    pending = []
    conflicts = []
    for relative, entry in files.items():
        target = check_path(project, relative)
        data = entry.read_bytes()
        executable = bool(entry.stat().st_mode & 0o100)
        old = target.read_bytes() if target.exists() else None
        if old != data or (executable and not os.access(target, os.X_OK)):
            expected = tracked.get(str(relative))
            if expected is None and relative.parts[0] in CLIENTS:
                expected = legacy.get(str(Path(*relative.parts[2:])))
            if old is not None and (not update or expected != checksum(old)):
                conflicts.append(str(relative))
            else:
                pending.append((target, data, executable, old is not None))
        tracked[str(relative)] = checksum(data)
    if conflicts:
        raise ValueError("로컬 변경 또는 미등록 파일과 충돌합니다: " + ", ".join(conflicts))

    config = check_path(project, CONFIG)
    if not config.exists():
        pending.append((config, b'{"tracker": "local"}\n', False, False))
    manifest = project / MANIFEST
    encoded = (json.dumps(tracked, sort_keys=True, indent=2) + "\n").encode()
    if not manifest.exists() or manifest.read_bytes() != encoded:
        pending.append((manifest, encoded, False, manifest.exists()))
    for item in pending:
        write_file(*item)
    print(f"Jarvis 준비 완료: {project} · 확인 {len(files)}개 · 기록 {len(pending)}개")


def tracker(project):
    data = json.loads(check_path(project, CONFIG).read_text())
    provider = data.get("tracker") if isinstance(data, dict) else None
    if provider == "github":
        repo = data.get("repository")
        if not isinstance(repo, str) or not re.fullmatch(r"[a-zA-Z0-9-]+/[\w.-]+", repo, re.ASCII):
            raise ValueError("GitHub repository에는 owner/repo를 지정하세요.")
    elif provider == "jira":
        url = urlsplit(str(data.get("site_url", "")))
        key = data.get("project_key")
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or not isinstance(key, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key)):
            raise ValueError("Jira site_url과 project_key를 확인하세요.")
    elif provider != "local":
        raise ValueError("tracker는 local, jira, github 중 하나여야 합니다.")
    return provider


def doctor(source, project):
    print("tracker:", tracker(project))
    files = installed_files(source, project)
    tracked = read_manifest(project)
    errors = []
    for relative, entry in files.items():
        path = check_path(project, relative)
        if not path.exists():
            errors.append(f"누락 {relative}")
        elif checksum(path.read_bytes()) != tracked.get(str(relative)):
            errors.append(f"로컬 변경 또는 미등록 {relative}")
        elif path.read_bytes() != entry.read_bytes():
            print("업데이트 가능:", relative)
    for tool in ("git", "specify", "helm", "gitleaks"):
        print(tool, shutil.which(tool) or "미설치 (해당 기능 사용 시 확인)")
    if errors:
        raise ValueError("\n".join(errors))
    print(f"설치 확인 완료 · {len(files)}개 파일")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    workspace = commands.add_parser("workspace", help="상위 폴더와 기존 Jarvis 설치본 연결")
    workspace.add_argument("project", type=Path)
    workspace.add_argument("--member", action="append", required=True, metavar="ROLE=FOLDER")
    for name in ("init", "update", "doctor", "list", "status", "resume", "plan", "brief", "refs", "install-hooks"):
        cmd = commands.add_parser(name)
        if name in ("resume", "brief"):
            cmd.add_argument("job", help="이어갈 작업 ID")
        if name == "brief":
            cmd.add_argument("task", help="담당 작업 ID")
        if name == "plan":
            cmd.add_argument("file", type=Path, help="조율자가 분해한 요청 JSON")
        if name == "refs":
            cmd.add_argument("project", type=Path)
            cmd.add_argument("paths", nargs="+", help="프로젝트 루트 기준의 파일 경로")
        else:
            cmd.add_argument("project", nargs="?", type=Path, default=Path.cwd())
        if name in ("init", "update"):
            cmd.add_argument("--flow", help="플로우 이름")
        if name == "install-hooks":
            cmd.add_argument("--branches", action="store_true", help="프로젝트의 .jarvis/policy.json 적용")
            cmd.add_argument("--gitleaks", metavar="PATH")
            cmd.add_argument("--config", type=Path)
            auth = cmd.add_mutually_exclusive_group()
            auth.add_argument("--jira-reader", metavar="PATH", help="신뢰하는 Jira 조회 실행 파일의 절대 경로")
            auth.add_argument("--jira-rest", action="store_true", help="기존 조회 프로그램 대신 Jira Cloud API 사용")
    args = parser.parse_args()
    project = args.project.expanduser().resolve()
    source = Path(__file__).resolve().parent
    if not project.is_dir():
        parser.error(f"프로젝트 디렉터리를 찾을 수 없습니다: {project}")
    try:
        if args.command == "workspace":
            sys.path.insert(0, str(source / "shared/skills/jarvis-workflow/scripts"))
            from workspace import link
            print(json.dumps(link(project, args.member), ensure_ascii=False))
        elif args.command == "install-hooks":
            from jarvis_gitleaks import install as install_hooks
            install_hooks(project, args.gitleaks, args.config, args.jira_reader, args.jira_rest)
            if args.branches:
                sys.path.insert(0, str(source / "shared/skills/jarvis-workflow/scripts"))
                from jarvis_gitleaks import enable_branches
                enable_branches(project)
        elif args.command in ("init", "update"):
            install(source, project, args.flow, update=args.command == "update")
        elif args.command == "doctor":
            doctor(source, project)
        elif args.command == "list":
            known = {p.parts[2] for p in collect_files(source, None) if p.parts[0] in CLIENTS}
            for client in CLIENTS:
                print(client, *sorted(known & installed_skills(project, client)))
        else:
            scripts = source / "shared/skills/jarvis-workflow/scripts"
            if args.command == "refs":
                script, action = scripts / "standards.py", ["--", *args.paths]
            else:
                script = scripts / "memory.py"
                if args.command == "plan":
                    action = ["plan", args.file.resolve()]
                elif args.command == "brief":
                    action = ["brief", args.job, args.task]
                else:
                    action = ["list"] if args.command == "status" else ["resume", args.job]
            result = subprocess.run([sys.executable, "-B", script, *action], cwd=project)
            sys.exit(result.returncode)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Jarvis 오류: {error}\n")


if __name__ == "__main__":
    main()
