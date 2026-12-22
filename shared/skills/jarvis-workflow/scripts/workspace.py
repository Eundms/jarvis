"""Explicit, local membership for a directory of independent Git checkouts."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from uuid import uuid4


ROOT = Path(".jarvis/workspace.json")
ANCHOR = Path(".jarvis/workspace-id.json")
MEMBER = Path(".jarvis/workspace-member.json")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def checked(path):
    if path.resolve() != path:
        raise ValueError(f"워크스페이스 경로에 심볼릭 링크를 사용할 수 없습니다: {path}")
    return path


def read(path):
    data = json.loads(checked(path).read_text())
    if not isinstance(data, dict):
        raise ValueError(f"설정을 확인하세요: {path}")
    return data


def tracker(folder):
    config = read(folder / ".jarvis/config.json")
    return tuple(config.get(k) for k in ("tracker", "site_url", "project_key", "repository"))


def git_at(folder, *args):
    return subprocess.check_output(["git", "-C", str(folder), *args],
                                   stderr=subprocess.DEVNULL, text=True).strip()


def validate(root, members):
    if not isinstance(members, dict) or len(members) < 2:
        raise ValueError("별칭과 직속 저장소 이름을 두 개 이상 지정하세요.")
    names = [*members, *members.values()]
    if not all(isinstance(n, str) and NAME.fullmatch(n) for n in names):
        raise ValueError("저장소는 직속 하위 폴더로만 지정하세요.")
    if len({name.casefold() for name in members.values()}) != len(members) or any(
            a in members.values() and a != n for a, n in members.items()):
        raise ValueError("저장소 별칭과 경로가 중복됩니다.")
    if (root / ".git").exists() or (root / MEMBER).exists():
        raise ValueError("별도의 Git 저장소가 아닌 상위 폴더에서 연결하세요.")
    expected = tracker(root)
    for name in members.values():
        folder = checked(root / name)
        checked(folder / ".git")
        if not (folder / ".git").exists() or Path(git_at(folder, "rev-parse", "--show-toplevel")) != folder:
            raise ValueError(f"Git 루트가 아닙니다: {folder}")
        if tracker(folder) != expected:
            raise ValueError(f"상위 폴더와 티켓 설정이 다릅니다: {name}")


@dataclass(frozen=True)
class Workspace:
    root: Path
    members: dict
    origin: str | None = None

    def path(self, name):
        """Always persist physical paths relative to the workspace, including on resume."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("저장소 안의 경로가 필요합니다.")
        p = Path(name)
        if not p.parts or p.is_absolute() or any(part.casefold() in (".git", "..", ".jarvis")
                                                for part in p.parts):
            raise ValueError(f"허용하지 않는 작업 경로입니다: {name}")
        if p.parts[0] not in self.members.values():
            if not self.origin:
                raise ValueError(f"등록된 저장소 폴더로 경로를 시작하세요: {name}")
            p = Path(self.origin) / p
        checked(self.root / p)
        return str(p)

    def prepare(self, data, saving=False):
        paths = data.get("paths", [])
        repos = data.get("repositories", [])
        if not isinstance(paths, list) or not isinstance(repos, list) or not all(
                isinstance(r, str) for r in repos):
            raise ValueError("paths와 repositories는 문자열 목록이어야 합니다.")
        canonical = list(dict.fromkeys(self.path(p) for p in paths))
        targets = {Path(p).parts[0] for p in canonical}
        declared = {self.members.get(r, r) for r in repos}
        if declared - set(self.members.values()) or (saving and declared - targets):
            raise ValueError("등록 저장소별로 검증할 실제 경로를 지정하세요.")
        return dict(data, paths=canonical, repositories=sorted(targets | declared))

    def heads(self, paths):
        names = sorted({Path(self.path(p)).parts[0] for p in paths})
        return {name: git_at(self.root / name, "rev-parse", "--verify", "HEAD") for name in names}

    def previous(self, table, job=None):
        """Read legacy evidence in place. Never update or migrate a checkout DB."""
        for name in self.members.values():
            folder = self.root / name
            gitdir = Path(git_at(folder, "rev-parse", "--absolute-git-dir"))
            path = checked(gitdir / "jarvis/state.sqlite3")
            if not path.is_file():
                continue
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
            try:
                db.row_factory = sqlite3.Row
                if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                    continue
                sql = {"jobs": "SELECT * FROM jobs", "failures": "SELECT * FROM failures"}[table]
                rows = db.execute(sql) if job is None else db.execute(sql + " WHERE job=?", (job,))
                for row in rows:
                    yield name, dict(row)
            finally:
                db.close()


def current():
    here = Path.cwd()
    member = (here / MEMBER).exists() or (here / MEMBER).is_symlink()
    root = here.parent if member else here
    if not member and not (root / ROOT).exists() and not (root / ROOT).is_symlink():
        # Stay closed even before the first DB write. Standalone context walks the whole tree.
        if (root / ANCHOR).exists() or (root / ANCHOR).is_symlink() or (root / ".jarvis/state.sqlite3").exists():
            raise ValueError("워크스페이스 설정이 누락됐습니다. 같은 workspace 명령으로 복구하세요.")
        parent = here.parent / ROOT
        registered = read(parent).get("members") if parent.is_file() else None
        if isinstance(registered, dict) and here.name in registered.values():
            raise ValueError("연결 파일이 누락됐습니다. 상위에서 workspace 설정을 복구하세요.")
        return None
    manifest = read(root / ROOT)
    members, identity = manifest.get("members"), manifest.get("id")
    validate(root, members)
    if not isinstance(identity, str) or not identity or (member and here.name not in members.values()):
        raise ValueError("워크스페이스 연결을 확인하세요.")
    if read(root / ANCHOR) != {"id": identity}:
        raise ValueError("워크스페이스 ID가 일치하지 않습니다.")
    for name in members.values():
        if read(root / name / MEMBER) != {"id": identity, "folder": name}:
            raise ValueError(f"저장소 연결이 일치하지 않습니다: {name}")
    return Workspace(root, members, here.name if member else None)


def enter():
    space = current()
    if space:
        os.chdir(space.root)
    return space


def link(root, pairs):
    """Validate every member before creating any links. Repeat runs are safe."""
    members = {}
    for pair in pairs:
        key, equal, value = pair.partition("=")
        if not equal or key in members:
            raise ValueError("--member 별칭=폴더 형식으로 중복 없이 지정하세요.")
        members[key] = value
    validate(root, members)
    path = checked(root / ROOT)
    anchor = checked(root / ANCHOR)
    existing = next((p for p in (anchor, path) if p.exists()), None)
    if existing is None and (root / ".jarvis/state.sqlite3").exists():
        raise ValueError("기존 공유 DB의 연결 설정을 먼저 복구하세요.")
    identity = read(existing).get("id") if existing else uuid4().hex
    if not identity:
        raise ValueError("워크스페이스 ID를 확인하세요.")
    configs = {anchor: {"id": identity}, path: {"id": identity, "members": members}}
    for folder in (root, *(root / n for n in members.values())):
        for client in (".agents", ".claude"):
            script = Path(client) / "skills/jarvis-workflow/scripts/workspace.py"
            if checked(folder / script).read_bytes() != Path(__file__).read_bytes():
                raise ValueError(f"Jarvis 설치를 먼저 갱신하세요: {folder}")
        if folder != root:
            configs[checked(folder / MEMBER)] = {"id": identity, "folder": folder.name}
    for target, expected in configs.items():
        if target.exists() and read(target) != expected:
            raise ValueError(f"기존 연결과 다릅니다: {target}")
    for target, expected in configs.items():
        if not target.exists():
            with target.open("x", encoding="utf-8") as stream:
                json.dump(expected, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
    return members
