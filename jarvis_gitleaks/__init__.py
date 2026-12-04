"""Install a checkout-local hook chain without modifying the previous hooks directory."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parent
# Dangling links leave absent hooks inactive and also pick up later installs.
OTHER_HOOKS = """applypatch-msg pre-applypatch post-applypatch prepare-commit-msg
commit-msg post-commit pre-merge-commit pre-rebase post-checkout post-merge
pre-receive update proc-receive post-receive post-update push-to-checkout
pre-auto-gc post-rewrite sendemail-validate fsmonitor-watchman p4-changelist
p4-prepare-changelist p4-post-changelist p4-pre-submit post-index-change
reference-transaction""".split()


def install(project, binary=None, rules_file=None):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(project), *args], text=True).rstrip("\n")

    root = Path(git("rev-parse", "--show-toplevel"))
    gitdir = Path(git("rev-parse", "--absolute-git-dir"))
    current = Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks")).resolve()
    dest = gitdir / "jarvis-gitleaks"
    if root != project:
        raise ValueError(f"대상 프로젝트의 Git 루트를 지정하세요: {root}")
    extra = None
    if rules_file is not None:
        specified = (root / rules_file).resolve()
        if not specified.is_file():
            raise ValueError(f"탐지 규칙 파일 누락: {specified}")
        extra = str(specified.relative_to(root)) if specified.is_relative_to(root) else str(specified)
    if current == dest / "hooks":
        settings = json.loads((dest / "settings.json").read_bytes())
        if binary and os.path.abspath(shutil.which(binary) or "") != settings["binary"]:
            raise ValueError("이미 다른 Gitleaks 실행 파일로 설치되어 있습니다.")
        if extra and extra not in settings["required_rules"]:
            raise ValueError("기존 설치의 탐지 규칙 구성이 다릅니다.")
        if not os.access(settings["binary"], os.X_OK):
            raise ValueError("설치 시 지정한 Gitleaks 실행 파일을 찾을 수 없습니다.")
        print(f"Jarvis 보안 훅이 이미 설치되어 있습니다: {root}")
        return
    if os.path.lexists(dest):
        raise ValueError(f"기존 로컬 설치 경로를 확인하세요: {dest}")
    executable = shutil.which(binary or "gitleaks")
    if not executable:
        raise ValueError("Gitleaks를 설치하거나 --gitleaks로 실행 파일을 지정하세요.")
    executable = os.path.abspath(executable)
    subprocess.run([executable, "version"], check=True)
    rules = [name for name in (".githooks/gitleaks.toml", ".gitleaks.toml") if (root / name).is_file()]
    if extra and extra not in rules:
        rules.append(extra)
    settings = {"binary": executable, "previous_hooks": str(current), "required_rules": rules}

    with tempfile.TemporaryDirectory(dir=gitdir) as temporary:
        package = Path(temporary) / "package"
        hooks = package / "hooks"
        hooks.mkdir(parents=True)
        for name in ("gate.py", "gitleaks.toml"):
            shutil.copyfile(SOURCE / name, package / name)
        (package / "settings.json").write_text(json.dumps(settings) + "\n")
        for event in ("pre-commit", "pre-push"):
            wrapper = hooks / event
            wrapper.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} '
                               f'{shlex.quote(str(dest / "gate.py"))} {event} "$@"\n')
            wrapper.chmod(0o755)
        names = set(OTHER_HOOKS)
        if current.is_dir():
            names.update(entry.name for entry in current.iterdir())
        for name in names - {"pre-commit", "pre-push"}:
            (hooks / name).symlink_to(current / name)
        git("config", "--file", str(package / "config"), "core.hooksPath", str(dest / "hooks"))
        package.rename(dest)

    # Match this checkout only, including when its git dir belongs to a linked worktree.
    pattern = "".join("\\" + ch if ch in "*?[\\" else ch for ch in str(gitdir))
    key = f"includeIf.gitdir:{pattern}.path"
    cfg = str(dest / "config")
    worktree_config = subprocess.run(
        ["git", "-C", str(project), "config", "--bool", "--get", "extensions.worktreeConfig"],
        capture_output=True, text=True,
    )
    scope = "--worktree" if worktree_config.stdout.strip() == "true" else "--local"
    try:
        git("config", scope, "--add", key, cfg)
        if Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks")) != dest / "hooks":
            raise ValueError("기존 Git 설정에서 Jarvis 훅 경로를 활성화할 수 없습니다.")
    except (ValueError, OSError, subprocess.SubprocessError):
        subprocess.run(["git", "-C", str(project), "config", scope, "--fixed-value",
                        "--unset-all", key, cfg], capture_output=True)
        shutil.rmtree(dest)
        raise
    print(f"Jarvis pre-commit·pre-push 설치 완료: {root}")
