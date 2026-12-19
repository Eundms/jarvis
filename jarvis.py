#!/usr/bin/env python3
"""Install the Jarvis project workflow."""
import argparse
import os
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
                if target in files:
                    raise ValueError(f"플로우 설치 경로 중복: {target}")
                files[target] = entry
    return files


def install(source: Path, project: Path, flow: str | None = None) -> None:
    files = collect_files(source, flow)
    conflicts = []
    pending = []
    for relative, entry in files.items():
        contents = entry.read_bytes()
        executable = bool(entry.stat().st_mode & 0o100)
        target = project / relative
        parents = list(relative.parents)[:-1]
        if any((project / parent).is_symlink() or
               ((project / parent).exists() and not (project / parent).is_dir())
               for parent in parents):
            conflicts.append(relative)
        elif target.is_symlink() or (target.exists() and
                (not target.is_file() or target.read_bytes() != contents or
                (executable and not os.access(target, os.X_OK)))):
            conflicts.append(relative)
        elif not target.exists():
            pending.append((target, contents, executable))

    if conflicts:
        raise ValueError("기존 파일이나 경로와 충돌합니다: " + ", ".join(map(str, conflicts)))

    for target, contents, executable in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent) as temporary:
            temporary.write(contents)
            temporary.flush()
            if executable:
                os.fchmod(temporary.fileno(), 0o700)
            try:
                target.hardlink_to(temporary.name)
            except FileExistsError:
                if (target.is_symlink() or not target.is_file() or target.read_bytes() != contents
                        or (executable and not os.access(target, os.X_OK))):
                    raise ValueError(f"설치 중 경로가 변경됐습니다: {target}") from None

    print(f"Jarvis 준비 완료: {project}")
    print(f"파일 {len(files)}개 확인.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "install-hooks"])
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    parser.add_argument("--flow", help="init으로 설치할 플로우 이름 (생략하면 전체 설치)")
    parser.add_argument("--gitleaks", metavar="PATH", help="install-hooks용 Gitleaks 실행 파일")
    parser.add_argument("--config", type=Path, help="install-hooks용 추가 탐지 규칙 (프로젝트 기준 경로)")
    args = parser.parse_args()
    if args.command == "init" and (args.config or args.gitleaks):
        parser.error("--config 및 --gitleaks는 install-hooks에서 사용합니다.")
    if args.command == "install-hooks" and args.flow:
        parser.error("--flow는 init에서 사용합니다.")
    project = args.project.expanduser().resolve()
    if not project.is_dir():
        parser.error(f"프로젝트 디렉터리를 찾을 수 없습니다: {project}")
    try:
        if args.command == "install-hooks":
            from jarvis_gitleaks import install as install_hooks
            install_hooks(project, args.gitleaks, args.config)
        else:
            install(Path(__file__).resolve().parent, project, args.flow)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Jarvis 설치 오류: {error}\n")


if __name__ == "__main__":
    main()
