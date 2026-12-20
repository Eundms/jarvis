"""Persist handoffs and route independent reviews and QA in one transaction."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess

from project import database, digest, git, local_file
from route_qa import failure_key, has_text, read_object, route


def version(paths):
    try:
        head = git("rev-parse", "--verify", "HEAD").decode().strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        head = None
    files = {}
    for name in sorted(paths):
        path = local_file(name)
        if path.exists() and not path.is_file():
            raise ValueError(f"검증 대상은 일반 파일이어야 합니다: {name}")
        files[name] = [digest(path), path.stat().st_mode] if path.exists() else None
    data = json.dumps([head, files], sort_keys=True).encode()
    return "sha256:" + hashlib.sha256(data).hexdigest()


# Only record() may advance a change from review to QA or finish a job.
START = {"planner", "architect", "developer", "reproduce", "review", "qa"}
SAVE_NEXT = {
    "planner": {"planner", "architect", "developer", "qa"},
    "architect": {"architect", "developer", "qa"},
    "developer": {"developer", "reproduce", "review"},
    "reproduce": START,
    "review": {"review", "developer"},
    "qa": {"review", "developer", "qa"},
    "reassign": START,
    "blocked": START,
    "stopped": START,
}


def checkpoint(data, previous):
    for field in ("flow", "goal", "handoff", "next"):
        if not has_text(data.get(field)):
            raise ValueError(f"인계에 {field}가 필요합니다.")
    if data.get("mode") not in ("change", "verify"):
        raise ValueError("mode는 change 또는 verify입니다.")
    paths = data.get("paths")
    if not isinstance(paths, list) or not paths or not all(has_text(p) for p in paths):
        raise ValueError("작업 대상과 검증 입력 파일 목록(paths)이 필요합니다.")
    if previous and (previous["flow"], previous["mode"]) != (data["flow"], data["mode"]):
        raise ValueError("작업의 플로우나 수정 권한을 바꿀 수 없습니다.")
    stage = data["next"]
    allowed = SAVE_NEXT[previous["next"]] if previous else START
    if stage not in allowed | {"blocked", "stopped"}:
        raise ValueError(f"허용되지 않은 단계 전환입니다: {stage}")
    if data["mode"] == "change" and stage == "qa":
        raise ValueError("수정본은 독립 리뷰 통과 후 QA에 전달됩니다.")
    if data["mode"] == "verify" and stage in ("developer", "review"):
        raise ValueError("검증 전용 작업입니다.")
    required = data.get("required", {})
    if not isinstance(required, dict) or not all(has_text(k) and has_text(v)
                                                 for k, v in required.items()):
        raise ValueError("required에 인수 조건 ID와 담당 작업 ID가 필요합니다.")
    if stage in ("review", "qa") and not required:
        raise ValueError("검증할 인수 조건을 지정하세요.")
    if previous and previous["required"].keys() - required.keys():
        raise ValueError("재개할 때 기존 필수 시나리오를 유지하세요.")
    developers = data.get("developers", [])
    if not isinstance(developers, list) or not all(has_text(d) for d in developers):
        raise ValueError("developers는 구현한 에이전트 ID 목록입니다.")
    if previous:
        developers = sorted(set(previous["developers"]).union(developers))
    if stage == "review" and not developers:
        raise ValueError("리뷰할 변경의 작성자를 지정하세요.")
    return {"flow": data["flow"], "goal": data["goal"], "mode": data["mode"],
            "paths": paths, "next": stage, "required": required, "developers": developers,
            "handoff": data["handoff"], "version": version(paths),
            "failure_history": previous.get("failure_history", []) if previous else [],
            "attempt": previous["attempt"] if previous else 1}


def record(db, job, state, stage, report):
    if stage != state["next"] or state["version"] != version(state["paths"]):
        raise ValueError("단계 또는 작업 파일이 바뀌었습니다. resume으로 다시 확인하세요.")
    actor = report.get("agent")
    if not has_text(actor) or actor in state["developers"] or actor == state.get("reviewer"):
        raise ValueError("작성자·리뷰어·QA는 독립된 에이전트 ID를 사용하세요.")
    result = route(state, report)
    for check in report["checks"]:
        if check["status"] != "fail":
            continue
        if not all(has_text(check.get(k)) for k in ("lesson", "regression")):
            raise ValueError("실패 항목에 원인·예방 요약(lesson)과 회귀 확인 방법(regression)이 필요합니다.")
        history = state.setdefault("failure_history", [])
        key = failure_key(state["version"], check)
        if key not in history:
            history.append(key)
        db.execute("INSERT INTO failures VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (job, stage, state["attempt"], json.dumps(state["paths"]), check["id"],
                    check["cause"], check["lesson"], check["regression"]))
    fields = ("id", "status", "cause", "lesson", "regression", "evidence")
    state["findings"] = [{k: check[k] for k in fields if k in check}
                         for check in report["checks"] if check["status"] != "pass"]
    state["decision"] = result
    state["last_agent"] = actor
    state["last_stage"] = stage
    decision = result["decision"]
    if decision == "passed" and stage == "review":
        state.update(next="qa", reviewer=actor)
    elif decision == "reassign":
        state["attempt"] += 1
        state["next"] = "reassign"
    else:
        state["next"] = {"passed": "done", "report": "reported", "blocked": "blocked"}[decision]
        if state["next"] == "done":
            state["handoff"] = f"QA 필수 조건 {len(report['checks'])}건 통과. 작업 완료."
        else:
            state["handoff"] = "미통과 항목과 재개 조건을 findings와 decision에서 확인하세요."
    return state


def execute(db, args):
    db.execute("CREATE TABLE IF NOT EXISTS jobs (job TEXT PRIMARY KEY, rev INTEGER, state TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS failures
                  (job TEXT, stage TEXT, attempt INTEGER, paths TEXT, id TEXT,
                   cause TEXT, lesson TEXT, regression TEXT)""")
    if args.action == "list":
        jobs = []
        for job, rev, data in db.execute("SELECT * FROM jobs ORDER BY job"):
            state = json.loads(data)
            jobs.append({"job": job, "rev": rev, "next": state["next"], "goal": state["goal"]})
        return jobs
    if args.action == "recall":
        focus = [local_file(p) for p in args.paths]
        matches = []
        for row in db.execute("SELECT * FROM failures ORDER BY rowid DESC"):
            item = dict(row)
            item["paths"] = json.loads(item["paths"])
            if any(Path(p).is_relative_to(base) for base in focus for p in item["paths"]):
                matches.append(item)
        return matches

    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT rev,state FROM jobs WHERE job=?", (args.job,)).fetchone()
    rev, state = (row["rev"], json.loads(row["state"])) if row else (0, None)
    if not row and args.action != "save":
        raise ValueError("저장된 작업 ID를 찾을 수 없습니다.")
    if args.action == "resume":
        return dict(state, job=args.job, rev=rev, stale=state["version"] != version(state["paths"]))
    if args.rev != rev:
        raise ValueError(f"현재 rev는 {rev}입니다. 저장된 작업을 다시 읽으세요.")
    if state and state["next"] in ("done", "reported"):
        raise ValueError("종료된 작업입니다. 새 작업 ID를 사용하세요.")
    data = read_object(args.file)
    if args.action == "save":
        state = checkpoint(data, state)
    else:
        state = record(db, args.job, state, args.action, data)
    db.execute("INSERT OR REPLACE INTO jobs VALUES (?, ?, ?)",
               (args.job, rev + 1, json.dumps(state, ensure_ascii=False)))
    return dict(state, job=args.job, rev=rev + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list")
    commands.add_parser("recall").add_argument("paths", nargs="+")
    commands.add_parser("resume").add_argument("job")
    for action in ("save", "review", "qa"):
        command = commands.add_parser(action)
        command.add_argument("job")
        command.add_argument("file", type=Path)
        command.add_argument("--rev", type=int, required=True)
    args = parser.parse_args()
    try:
        with database() as db:
            result = execute(db, args)
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
