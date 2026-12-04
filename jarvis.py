#!/usr/bin/env python3
"""Install the Jarvis project workflow."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile


def install(source: Path, project: Path) -> None:
    skills = source / "skills"
    files = {Path(".jarvis/jira.json"): (source / "config" / "jira.json").read_bytes()}
    for manifest in sorted(skills.glob("jarvis-*/SKILL.md")):
        for entry in sorted(manifest.parent.rglob("*")):
            if entry.is_file():
                contents = entry.read_bytes()
                for destination in (".agents", ".claude"):
                    files[Path(destination) / "skills" / entry.relative_to(skills)] = contents

    conflicts = []
    pending = []
    for relative, contents in files.items():
        target = project / relative
        parents = list(relative.parents)[:-1]
        if any((project / parent).is_symlink() or
               ((project / parent).exists() and not (project / parent).is_dir())
               for parent in parents):
            conflicts.append(relative)
        elif target.is_symlink() or (target.exists() and
                (not target.is_file() or target.read_bytes() != contents)):
            conflicts.append(relative)
        elif not target.exists():
            pending.append((target, contents))

    if conflicts:
        raise ValueError("기존 파일이나 경로와 충돌합니다: " + ", ".join(map(str, conflicts)))

    for target, contents in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent) as temporary:
            temporary.write(contents)
            temporary.flush()
            try:
                target.hardlink_to(temporary.name)
            except FileExistsError:
                if target.is_symlink() or not target.is_file() or target.read_bytes() != contents:
                    raise ValueError(f"설치 중 경로가 변경됐습니다: {target}") from None

    print(f"Jarvis 준비 완료: {project}")
    print(f"파일 {len(files)}개 확인. 프로젝트 Jira 설정: .jarvis/jira.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init"])
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd())
    args = parser.parse_args()
    project = args.project.expanduser().resolve()
    if not project.is_dir():
        parser.error(f"프로젝트 디렉터리를 찾을 수 없습니다: {project}")
    try:
        install(Path(__file__).resolve().parent, project)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Jarvis 설치 오류: {error}\n")


if __name__ == "__main__":
    main()
