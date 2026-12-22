"""Installed locally by jarvis.py install-hooks. Invoked by Git, from the worktree."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import tickets

HERE = Path(__file__).resolve().parent
RULE_FILES = (".githooks/gitleaks.toml", ".gitleaks.toml")


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def check_paths(names):
    for raw in names.split(b"\0"):
        path = Path(os.fsdecode(raw))
        name = path.name.lower()
        if (name == ".env" or (name.startswith(".env.") and name not in {".env.example", ".env.template"})
                or name in {"firebase-service-account.json", "id_rsa", "id_ed25519", "private_key.der"}
                or name.endswith((".p12", ".pfx", ".jks", ".private-key", ".secret.yml", ".secret.yaml"))
                or ".secrets" in path.parts):
            raise ValueError(f"민감 파일명 탐지: {str(path)!r}")


def scan(settings, args):
    configs = list(settings["required_rules"])
    for name in RULE_FILES:
        if Path(name).is_file() and name not in configs:
            configs.append(name)
    for config in configs or [HERE / "gitleaks.toml"]:
        if not Path(config).is_file():
            raise ValueError(f"탐지 규칙 파일 누락: {str(config)!r}")
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "report.json"
            result = subprocess.run(
                [settings["binary"], "git", "--config", config, "--redact=100", "--exit-code=42",
                 "--report-format=json", "--report-path", report, *args, "."],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            if result.returncode == 42:
                for item in json.loads(report.read_bytes()):
                    print(f"{item.get('Commit', '')[:10]} {item['File']!r}:{item['StartLine']} "
                          f"({item['RuleID']})", file=sys.stderr)
                raise ValueError("비밀값이 탐지되었습니다.")
            result.check_returncode()


def commit(oid):
    result = subprocess.run(["git", "rev-parse", "--verify", "--quiet", oid + "^{commit}"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return result.stdout.decode().strip() if result.returncode == 0 else ""


def check_push(settings, updates, remote):
    known_remote = None
    jira = settings.get("jira")
    verified = set()
    for line in updates.splitlines():
        _, tip_oid, _, old_oid = line.split()
        if not tip_oid.strip(b"0"):
            continue
        tip = commit(tip_oid.decode("ascii"))
        if not tip:
            raise ValueError("전송할 참조의 커밋을 확인할 수 없습니다.")
        base = commit(old_oid.decode("ascii")) if old_oid.strip(b"0") else ""
        if base:
            excluded = [base]
        else:
            if known_remote is None:
                refs = git("ls-remote", "--heads", "--tags", "--", remote)
                known_remote = sorted({c for row in refs.splitlines()
                                       if (c := commit(row.split()[0].decode("ascii")))})
            excluded = known_remote
        revisions = [tip, *("^" + c for c in excluded)]
        if not git("rev-list", "--max-count=1", *revisions, "--").strip():
            continue
        history = ["--root", "--diff-merges=first-parent", "--no-renames"]
        check_paths(git("log", "--format=", "--name-only", "--diff-filter=AMT", "-z",
                        *history, *revisions, "--"))
        scan(settings, ["--log-opts=" + " ".join(history + revisions)])
        if jira:
            messages = git("log", "--format=%B", "-z", *revisions, "--")
            for message in messages.removesuffix(b"\0").split(b"\0"):
                key = tickets.ticket_key(message.partition(b"\n")[0].decode("utf-8"), jira["project"])
                if key not in verified:
                    tickets.validate(jira, key)
                    verified.add(key)


def previous(settings, event, args, data=None):
    hook = Path(settings["previous_hooks"]) / event
    if hook.is_file() and os.access(hook, os.X_OK):
        result = subprocess.run([hook, *args], input=data)
        if result.returncode:
            sys.exit(result.returncode)


def main():
    settings = json.loads((HERE / "settings.json").read_bytes())
    event, *args = sys.argv[1:]
    updates = sys.stdin.buffer.read() if event == "pre-push" else b""
    if "branches" in settings and event != "prepare-commit-msg":
        import branches
        branches.hook(settings["branches"], event, args, updates.decode())
    if event == "pre-commit":
        previous(settings, event, args)
        check_paths(git("diff", "--cached", "--name-only", "--no-renames", "--diff-filter=AMT", "-z", "--"))
        scan(settings, ["--pre-commit", "--staged"])
    elif event in ("prepare-commit-msg", "commit-msg") and args:
        previous(settings, event, args)
        jira = settings["jira"]
        subject = Path(args[0]).read_bytes().partition(b"\n")[0].decode("utf-8")
        key = tickets.ticket_key(subject, jira["project"])
        tickets.validate(jira, key)
    elif event == "pre-push" and len(args) == 2:
        check_push(settings, updates, args[1])
        previous(settings, event, args, updates)
    else:
        raise ValueError("Git 훅 호출 인수를 확인하세요.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        # Neither command arguments (which may contain remote credentials) nor
        # raw scanner output belongs in a hook diagnostic.
        print(str(exc) if type(exc) is ValueError else "비밀값 검사를 완료하지 못했습니다.",
              file=sys.stderr)
        sys.exit(1)
