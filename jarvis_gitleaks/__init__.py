"""Install a checkout-local hook chain without modifying the previous hooks directory."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from .tickets import policy

SOURCE = Path(__file__).resolve().parent
# Dangling links leave absent hooks inactive and also pick up later installs.
OTHER_HOOKS = """applypatch-msg pre-applypatch post-applypatch prepare-commit-msg
commit-msg post-commit pre-merge-commit pre-rebase post-checkout post-merge
pre-receive update proc-receive post-receive post-update push-to-checkout
pre-auto-gc post-rewrite sendemail-validate fsmonitor-watchman p4-changelist
p4-prepare-changelist p4-post-changelist p4-pre-submit post-index-change
reference-transaction""".split()


MESSAGES = ("prepare-commit-msg", "commit-msg")
LEGACY_GATE = "35adbedc310ed950addb44894e7499e75407fe2eec7dbc994891784d0c1f6840"


def wrapper(dest, event):
    return (f'#!/bin/sh\nexec {shlex.quote(sys.executable)} -B '
            f'{shlex.quote(str(dest / "gate.py"))} {event} "$@"\n')


def replace_file(target, data, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)


def enable_jira(dest, settings, jira):
    """Upgrade only Jarvis-owned files, never follow a link into the original hooks."""
    old = settings.get("jira")
    if old and (not jira or (old["site"], old["project"]) != (jira["site"], jira["project"])):
        raise ValueError("기존 Jira 사이트와 프로젝트 설정을 유지하세요.")
    if not jira:
        return
    hooks = dest / "hooks"
    for event in MESSAGES:
        path = hooks / event
        if old:
            owned = not path.is_symlink() and path.is_file() and path.read_text() == wrapper(dest, event)
        else:
            owned = path.is_symlink() and path.readlink() == Path(settings["previous_hooks"]) / event
        if not owned:
            raise ValueError(f"로컬 훅 변경을 확인하세요: {event}")
    gate = dest / "gate.py"
    checksums = settings.get("managed", {"gate.py": LEGACY_GATE})
    for name in ("gate.py", "tickets.py"):
        target = dest / name
        if target.is_symlink() or (target.exists() and
                hashlib.sha256(target.read_bytes()).hexdigest() != checksums.get(name)):
            raise ValueError(f"로컬 검사기 변경을 확인하세요: {name}")
    settings.update(jira=jira, managed=managed_files())
    replace_file(dest / "tickets.py", (SOURCE / "tickets.py").read_bytes())
    replace_file(gate, (SOURCE / "gate.py").read_bytes())
    replace_file(dest / "settings.json", (json.dumps(settings) + "\n").encode())
    for event in MESSAGES:
        replace_file(hooks / event, wrapper(dest, event).encode(), 0o755)


def managed_files():
    return {name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest()
            for name in ("gate.py", "tickets.py")}


def enable_branches(project):
    from branches import policy
    dest = project / ".git/jarvis-gitleaks"
    settings = json.loads((dest / "settings.json").read_bytes())
    rules = policy(project / ".jarvis/policy.json")
    if not settings["jira"] or settings["jira"]["project"] != rules["project"]:
        raise ValueError("브랜치 정책은 동일 프로젝트의 Jira 훅을 설치한 뒤 활성화하세요.")
    script = SOURCE.parent / "shared/skills/jarvis-workflow/scripts/branches.py"
    target = dest / "branches.py"
    if target.is_symlink() or (target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()
                               != settings.get("branch_checksum")):
        raise ValueError("설치된 브랜치 검사기의 로컬 변경을 확인하세요.")
    data = script.read_bytes()
    replace_file(target, data)
    settings.update(branches=rules, branch_checksum=hashlib.sha256(data).hexdigest())
    replace_file(dest / "settings.json", (json.dumps(settings) + "\n").encode())


def install(project, binary=None, rules_file=None, jira_reader=None, jira_rest=False):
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
        if not jira_rest and not jira_reader and settings.get("jira"):
            jira_reader = settings["jira"]["reader"]
        enable_jira(dest, settings, policy(project, jira_reader))
        print(f"Jarvis 보안 훅 설치 확인 완료: {root}")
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
    jira = policy(project, jira_reader)
    settings = {"binary": executable, "previous_hooks": str(current), "required_rules": rules,
                "jira": jira, "managed": managed_files()}

    with tempfile.TemporaryDirectory(dir=gitdir) as temporary:
        package = Path(temporary) / "package"
        hooks = package / "hooks"
        hooks.mkdir(parents=True)
        for name in ("gate.py", "tickets.py", "gitleaks.toml"):
            shutil.copyfile(SOURCE / name, package / name)
        (package / "settings.json").write_text(json.dumps(settings) + "\n")
        events = {"pre-commit", "pre-push"}
        if jira:
            events.update(MESSAGES)
        for event in events:
            file = hooks / event
            file.write_text(wrapper(dest, event))
            file.chmod(0o755)
        names = set(OTHER_HOOKS)
        if current.is_dir():
            names.update(entry.name for entry in current.iterdir())
        for name in names - events:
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
    print(f"Jarvis {' · '.join(sorted(events))} 설치 완료: {root}")
