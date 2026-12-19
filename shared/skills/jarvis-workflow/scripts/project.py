"""Keep coordinator state local to the current checkout."""
import hashlib
from pathlib import Path
import sqlite3
import subprocess


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def storage():
    try:
        root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    except (FileNotFoundError, subprocess.CalledProcessError):
        # Projects without Git still have a stable, private storage location.
        key = hashlib.sha256(bytes(Path.cwd())).hexdigest()
        return Path.home() / ".local/state/jarvis" / key
    if root.resolve() != Path.cwd():
        raise ValueError(f"프로젝트 루트에서 실행하세요: {root}")
    return Path(git("rev-parse", "--absolute-git-dir").decode().strip()) / "jarvis"


def database():
    directory = storage()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "state.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    return db


def local_file(name):
    path = Path(name)
    if (not path.parts or path.is_absolute() or ".." in path.parts or ".git" in path.parts
            or path.resolve() != Path.cwd() / path):
        raise ValueError(f"프로젝트 안의 일반 파일 경로가 필요합니다: {name}")
    return path


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(131072), b""):
            checksum.update(block)
    return checksum.hexdigest()
