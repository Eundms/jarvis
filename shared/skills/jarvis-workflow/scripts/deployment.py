"""Gate promotion and record evidence locally. Never invoke a deployment system."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import workspace
import promotion

from activities import scenarios, validate_candidate
from memory import version
from project import database
from route_qa import has_text, read_object
from team import DEPLOYMENT_TEAM


# Each action describes an observed event, not a command to run.
TRANSITIONS = {
    "approve": ({"pending"}, "approved"),
    "start": ({"approved"}, "deploying"),
    "verify": ({"deploying"}, "verified"),
    "cancel": ({"pending", "approved"}, "cancelled"),
    "qa-pass": ({"awaiting_qa"}, "verified"),
    "fail": ({"deploying", "verified", "awaiting_qa"}, "failed"),
    "approve_rollback": ({"failed", "rollback_failed"}, "rollback_approved"),
    "rollback": ({"rollback_approved"}, "rolling_back"),
    "restored": ({"rolling_back"}, "rolled_back"),
    "rollback_failed": ({"rolling_back"}, "rollback_failed"),
}
PROMOTION = {"approve", "start", "verify", "qa-pass"}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def require_text(obj, *names):
    if not isinstance(obj, dict) or any(not has_text(obj.get(key)) for key in names):
        raise ValueError(f"필수 항목을 확인하세요. {', '.join(names)}")


def stale(state):
    try:
        return version(state["paths"], state["candidate"]) != state["version"]
    except (ValueError, OSError, subprocess.CalledProcessError):
        # A moved input must not prevent recording a failure or recovery.
        return True


def checked_release(db, job):
    """Read the authoritative QA result inside the plan or start transaction."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='jobs'").fetchone():
        raise ValueError("저장된 작업이 없습니다. 먼저 릴리즈 QA를 완료하세요.")
    row = db.execute("SELECT state FROM jobs WHERE job=?", (job,)).fetchone()
    release = json.loads(row[0]) if row else {}
    required = release.get("required", {})
    verified = release.get("verified", {})
    work = release.get("work", {})
    qa = release.get("last_agent")
    if (release.get("flow") != "release" or release.get("mode") != "verify"
            or release.get("next") != "done" or release.get("last_stage") != "qa"
            or release.get("decision", {}).get("decision") != "passed"
            or list(work.values()) != ["release"] or not scenarios(work).items() <= required.items()
            or not release.get("adaptive", {}).get("checks", {}).items() <= required.items()
            or required.keys() != verified.keys() or not all(map(has_text, verified.values()))
            or not has_text(qa) or not release.get("paths") or not has_text(release.get("version"))):
        raise ValueError("독립 QA를 통과한 릴리즈 작업 ID가 필요합니다.")
    managers = release.get("assignees", {})
    participants = [*managers.values(), *release.get("analysts", []), *release.get("developers", [])]
    if (managers.keys() != work.keys() or not all(map(has_text, participants))
            or qa.strip() in {person.strip() for person in participants}):
        raise ValueError("릴리즈 담당자와 독립된 QA 근거가 필요합니다.")
    validate_candidate(release.get("candidate"))
    return release


def plan(db, job, data):
    release = checked_release(db, job)
    if data.get("version") != release["version"] or stale(release):
        raise ValueError("QA를 통과한 버전과 현재 릴리즈가 다릅니다. 다시 검증하세요.")
    if (set(data) != {"version", "environments"} or not isinstance(data["environments"], list)
            or not data["environments"]):
        raise ValueError("version과 순서대로 정리한 environments 목록이 필요합니다.")
    environments = []
    names = set()
    for item in data["environments"]:
        keys = {"name", "previous", "health", "stop", "recovery"}
        require_text(item, *sorted(keys))
        name = item["name"]
        if set(item) != keys or name != name.strip() or name.casefold() in names:
            raise ValueError("환경의 항목과 이름을 확인하세요. 중복 환경은 허용하지 않습니다.")
        names.add(name.casefold())
        previous = item["previous"]
        if previous != "none" and not (
            re.fullmatch(r"git:[0-9a-f]{40}(?:[0-9a-f]{24})?|sha256:[0-9a-f]{64}", previous)
            and previous.split(":")[1].strip("0")
        ):
            raise ValueError("이전 배포의 고정 커밋 또는 다이제스트가 필요합니다. 첫 배포는 none을 사용하세요.")
        environments.append(dict(item, state="pending"))
    state = {"job": job, "version": release["version"], "candidate": release["candidate"],
             "paths": release["paths"], "qa": release["last_agent"], "team": DEPLOYMENT_TEAM,
             "environments": environments, "history": [], "created": now(), "rev": 1}

    promotion.configure(db, state, release)
    return state


def forward_blocker(stages, index, outdated):
    if outdated:
        return "릴리즈 검증 입력이 변경되었습니다. 새 후보로 다시 검증하세요."
    if any(s["state"] != "verified" for s in stages[:index]):
        return "앞선 환경의 배포 확인이 완료되지 않았습니다."
    return None


def describe(state):
    outdated = stale(state)
    environments = []
    for index, stage in enumerate(state["environments"]):
        blocker = forward_blocker(state["environments"], index, outdated)
        actions = [action for action, (allowed, _) in TRANSITIONS.items()
                   if stage["state"] in allowed and not (blocker and action in PROMOTION)]
        environments.append(dict(stage, recordable=actions, promotion_blocker=blocker))
    return dict(state, stale=outdated, environments=environments)


def check_start(db, job, state, event):
    release = checked_release(db, job)
    if (state["job"] != job or release["last_agent"] != state["qa"]
            or any(release[k] != state[k] for k in ("version", "paths", "candidate"))):
        raise ValueError("배포 계획이 현재 릴리즈 QA 근거와 일치하지 않습니다.")
    last = next((e for e in reversed(state["history"]) if e["environment"] == event["environment"]), {})
    if (last.get("action") != "approve" or last.get("version") != state["version"]
            or not has_text(last.get("actor")) or not has_text(last.get("evidence"))):
        raise ValueError("해당 환경의 승인 근거를 확인하세요.")


def record(db, job, state, event):
    required = {"version", "environment", "action", "actor", "evidence"}
    require_text(event, *sorted(required))
    action = event["action"]
    if event["version"] != state["version"] or action not in TRANSITIONS:
        raise ValueError("작업 버전과 배포 단계가 일치해야 합니다.")
    stages = state["environments"]
    index = next((i for i, s in enumerate(stages) if s["name"] == event["environment"]), None)
    if index is None:
        raise ValueError("계획에 없는 환경입니다.")
    stage = stages[index]
    allowed, target = TRANSITIONS[action]
    if stage["state"] not in allowed:
        raise ValueError(f"{stage['name']}의 현재 상태({stage['state']})에서 {action}을 기록할 수 없습니다.")
    if action in PROMOTION:
        promotion.guard(state, index, event)
        if action == "verify" and "policy" in state and index == 0:
            target = "awaiting_qa"
        if action == "qa-pass":
            required.update({"acceptance", "regression"})
        blocker = forward_blocker(stages, index, stale(state))
        if blocker:
            raise ValueError(blocker)
    if action in {"start", "verify", "qa-pass"}:
        required.add("candidate")
        if event.get("candidate") != state["candidate"]:
            raise ValueError("현장의 배포 후보가 QA를 통과한 후보와 다릅니다.")
    if action in {"rollback", "restored"}:
        required.add("target")
        if event.get("target") != stage["previous"]:
            raise ValueError("복구 대상이 환경별 계획과 다릅니다.")
    if action in {"verify", "restored"}:
        required.add("health")
        require_text(event, "health")
    if set(event) != required:
        raise ValueError(f"{action}에 허용된 항목을 확인하세요. {', '.join(sorted(required))}")
    if action == "fail" and index == 0 and "policy" in state:
        production = stages[1]
        if production["state"] not in {"pending", "approved", "cancelled"}:
            raise ValueError("운영 단계의 실패 및 복구 절차를 사용하세요.")
        production["state"] = "cancelled"
    if action == "start":
        check_start(db, job, state, event)
    state["rev"] += 1
    stage["state"] = target
    state["history"].append(dict(event, actor=event["actor"].strip(), at=now(),
                                 rev=state["rev"], state=target))


def execute(db, args):
    db.execute("CREATE TABLE IF NOT EXISTS deployments (job TEXT PRIMARY KEY, state TEXT NOT NULL)")
    if args.command == "list":
        summaries = []
        for (raw,) in db.execute("SELECT state FROM deployments ORDER BY job"):
            state = json.loads(raw)
            summaries.append({"job": state["job"], "product_version": state["candidate"]["product_version"],
                              "rc": state["candidate"]["rc"], "rev": state["rev"],
                              "environments": {s["name"]: s["state"] for s in state["environments"]}})
        return summaries
    if args.command != "status":
        db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT state FROM deployments WHERE job=?", (args.job,)).fetchone()
    if args.command == "plan":
        if row:
            raise ValueError("이미 배포 계획이 있습니다. status로 확인하세요.")
        state = plan(db, args.job, read_object(args.file))
        db.execute("INSERT INTO deployments VALUES (?,?)", (args.job, json.dumps(state)))
        return describe(state)
    if not row:
        raise ValueError("배포 계획이 없습니다.")
    state = json.loads(row[0])
    if args.command == "status":
        return describe(state)
    if args.rev != state["rev"]:
        raise ValueError(f"현재 배포 rev는 {state['rev']}입니다. status로 다시 확인하세요.")
    event = read_object(args.file)
    if args.command == "begin" and event.setdefault("action", "start") != "start":
        raise ValueError("begin은 승인된 환경의 start만 허용합니다.")
    record(db, args.job, state, event)
    result = describe(state)
    if event["action"] == "start" and result["stale"]:
        raise ValueError("배포 시작 중 검증 입력이 변경됐습니다. 다시 검증하세요.")
    db.execute("UPDATE deployments SET state=? WHERE job=?", (json.dumps(state), args.job))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    for name in ("plan", "record", "begin", "status"):
        cmd = commands.add_parser(name)
        cmd.add_argument("job", help="QA를 통과한 릴리즈 작업 ID")
        if name != "status":
            cmd.add_argument("file", type=Path)
        if name in ("record", "begin"):
            cmd.add_argument("--rev", type=int, required=True)
    try:
        args = parser.parse_args()
        if hasattr(args, "file"):
            args.file = args.file.resolve()
        workspace.enter()
        with database() as db:
            result = execute(db, args)
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
