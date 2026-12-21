"""Generate a private Markdown draft from local, pinned Git commit ranges."""
import argparse
import os
from pathlib import Path
import re
import subprocess


KEY = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]*-[1-9][0-9]*(?![A-Za-z0-9_])")


def git(root, *args):
    # Ignore inherited hook variables (e.g. GIT_DIR) and forbid lazy network fetches.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=root, env=env, stderr=subprocess.DEVNULL,
    ).decode("utf-8", errors="replace")


def history(name, root, base, target):
    if Path(git(root, "rev-parse", "--show-toplevel").rstrip("\n")).resolve() != root:
        raise ValueError(f"{name} 저장소의 작업 트리 루트를 지정하세요.")
    if git(root, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise ValueError(f"{name} 변경 범위를 확인하려면 전체 이력이 필요합니다.")
    for sha in (base, target):
        if (not re.fullmatch("[0-9a-f]{40}", sha)
                or git(root, "rev-parse", "--verify", sha + "^{commit}").strip() != sha):
            raise ValueError(f"{name}의 기준과 대상에 전체 커밋 SHA를 지정하세요.")
    git(root, "merge-base", "--is-ancestor", base, target)
    base_tree = git(root, "rev-parse", base + "^{tree}").strip()
    raw = git(root, "log", "--no-show-signature", "--no-notes", "--no-color", "--reverse",
              "--topo-order", "-z", "--encoding=UTF-8", "--format=%H%x00%P%x00%T%x00%B",
              f"{base}..{target}", "--")
    # A merge may carry its own ticket. Keep every SHA, group identical subjects.
    changes = {}
    records = iter(raw.split("\0")[:-1])
    for sha, parents, tree, message in zip(records, records, records, records, strict=True):
        title = message.partition("\n")[0].strip() or "제목 없음"
        title = "".join(c if c.isprintable() else " " for c in title).replace("`", "ˋ")
        keys = tuple(sorted(set(KEY.findall(message))))
        parent_ids = parents.split()
        merge = len(parent_ids) > 1
        # A previously deployed branch can enter the mainline through this merge.
        same_base = merge and base in parent_ids and tree == base_tree
        label = "병합 " if merge else ""
        changes.setdefault((title, keys, same_base), []).append(label + sha[:12])
    return changes


def draft(version, ranges):
    names, seen, tickets = set(), set(), set()
    lines = [f"# 릴리즈 노트 초안 · {version}"]
    for name, path, base, target in ranges:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", name) or name.lower() in names:
            raise ValueError("영문·숫자로 시작하는 서로 다른 컴포넌트 이름을 지정하세요.")
        names.add(name.lower())
        if not path.strip():
            raise ValueError(f"{name} 저장소 경로를 지정하세요.")
        root = Path(path).resolve(strict=True)
        base, target = base.lower(), target.lower()
        if (root, base, target) in seen:
            raise ValueError("동일한 저장소와 범위를 두 번 지정했습니다.")
        seen.add((root, base, target))
        changes = history(name, root, base, target)
        lines.extend(["", f"## {name}", "", f"비교 범위 `{base}..{target}`", ""])
        if not changes:
            lines.append("변경 없음")
        for (title, keys, same_base), revisions in changes.items():
            if not same_base:
                tickets.update(keys)
            prefix = "- **기준과 트리 동일** · " if same_base else "- "
            extra = sorted(set(keys) - set(KEY.findall(title))) if keys else ["키 없음"]
            lines.append(" · ".join([f"{prefix}`{title}`", *extra, ", ".join(revisions)]))
    lines.extend(["", "## 검토 사항", "", "- Jira 키 후보 · " + (", ".join(sorted(tickets)) or "없음"),
                  "- 티켓 포함 여부와 Jira 버전, 사용자 영향, 이행 및 복구 절차는 확인이 필요합니다.",
                  "- QA 결과와 실제 배포 상태는 별도로 확인하세요."])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--range", dest="ranges", nargs=4, action="append", required=True,
                        metavar=("COMPONENT", "ROOT", "BASE_SHA", "TARGET_SHA"))
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*", args.version):
        parser.error("제품 버전이나 빌드 식별자를 지정하세요.")
    try:
        print(draft(args.version, args.ranges))
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, subprocess.CalledProcessError):
        parser.error("로컬 저장소, 전체 커밋 SHA와 기준 → 대상의 조상 관계를 확인하세요.")


if __name__ == "__main__":
    main()
