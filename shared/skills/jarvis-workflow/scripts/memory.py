"""Persist handoffs and route independent reviews and QA in one transaction."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import workspace

from activities import baselines, scenarios, validate_candidate
from adaptive import adapt, brief
from project import database, digest, git, local_file
from route_qa import failure_key, has_text, read_object, route
from standards import bind, checks as reference_checks
from team import LEADS, assign


def version(paths, candidate=None, *, legacy=None):
    space = workspace.current()
    if space and not legacy:
        head = space.heads(paths)
    else:
        try:
            head = git(*(["-C", legacy] if legacy else []), "rev-parse", "--verify", "HEAD").decode().strip()
        except (FileNotFoundError, subprocess.CalledProcessError):
            head = None
    files = {}
    for name in sorted(paths):
        path = local_file(str(Path(legacy) / name) if legacy else name)
        if path.exists() and not path.is_file():
            raise ValueError(f"검증 대상은 일반 파일이어야 합니다: {name}")
        files[name] = [digest(path), path.stat().st_mode] if path.exists() else None
    # Keep legacy job hashes intact while binding release reports to all repositories.
    inputs = [head, files]
    if candidate is not None:
        inputs.append(candidate)
    data = json.dumps(inputs, sort_keys=True).encode()
    return "sha256:" + hashlib.sha256(data).hexdigest()


# Only record() may advance a change from review to QA or finish a job.
START = {"planner", "architect", "developer", "reproduce", "review", "qa",
         "consult", "design", "baseline", "diagnose", "document"}
SAVE_NEXT = {
    "consult": START,
    "planner": {"planner", "architect", "developer", "design", "qa"},
    "architect": {"architect", "design", "baseline", "developer", "qa"},
    "baseline": {"baseline", "developer", "review"},
    "design": {"design", "architect", "developer", "review", "document"},
    "developer": {"developer", "reproduce", "document", "review"},
    "document": {"document", "review"},
    "diagnose": {"consult", "diagnose", "qa"},
    "reproduce": START,
    "review": {"review", "developer", "document", "design"},
    "qa": {"review", "developer", "document", "design", "qa"},
    "reassign": START,
    "blocked": START,
    "stopped": START,
}


def plan(data):
    """Preview the routing decision before any tracker or database write."""
    if not has_text(data.get("flow")) or data["flow"] not in LEADS or not has_text(data.get("goal")):
        raise ValueError(f"goal과 지원하는 flow가 필요합니다: {sorted(LEADS)}")
    if data.get("mode") not in ("change", "verify") or not data.get("work"):
        raise ValueError("mode(change 또는 verify)와 work가 필요합니다.")
    if not isinstance(data.get("paths", []), list) or not all(has_text(p) for p in data.get("paths", [])):
        raise ValueError("paths에 대상 파일 목록을 지정하세요.")
    assignment = assign(data, None, {})
    adapt(data, assignment, {})
    return {"flow": data["flow"], "mode": data["mode"], **assignment}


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
    # Planning is itself a reviewable artifact in the standards flow.
    if data["flow"] == "standards" and previous and previous["next"] == "planner":
        allowed = allowed | {"review"}
    if stage not in allowed | {"blocked", "stopped"}:
        raise ValueError(f"허용되지 않은 단계 전환입니다: {stage}")
    if data["flow"] == "sre" and stage not in ("diagnose", "consult", "qa", "blocked", "stopped"):
        raise ValueError("운영 진단 단계만 사용할 수 있습니다.")
    if data["flow"] == "docs" and stage not in ("consult", "document", "review", "qa", "blocked", "stopped"):
        raise ValueError("문서화 단계만 사용할 수 있습니다.")
    if data["flow"] == "design" and stage not in ("consult", "design", "review", "qa", "blocked", "stopped"):
        raise ValueError("디자인 전용 플로우에서 제품 구현을 시작할 수 없습니다.")
    if data["flow"] == "standards":
        if stage not in ("consult", "planner", "design", "review", "qa", "blocked", "stopped"):
            raise ValueError("프로젝트 기준 작업에서는 제품 코드를 변경하지 않습니다.")
        if stage == "planner" and data["mode"] == "verify":
            raise ValueError("기준 검토는 consult 단계에서 읽기 전용으로 진행하세요.")
    if stage == "diagnose" and data["flow"] != "sre":
        raise ValueError("diagnose 단계는 sre 플로우에서 사용합니다.")
    if data["mode"] == "change" and stage == "qa":
        raise ValueError("수정본은 독립 리뷰 통과 후 QA에 전달됩니다.")
    if data["mode"] == "verify" and stage in ("developer", "design", "document", "review"):
        raise ValueError("검증 전용 작업입니다.")
    required = data.get("required", {})
    if not isinstance(required, dict) or not all(has_text(k) and has_text(v)
                                                 for k, v in required.items()):
        raise ValueError("required에 인수 조건 ID와 담당 작업 ID가 필요합니다.")
    assignment = assign(data, previous, required)
    adapt(data, assignment, previous or {})
    if (assignment.get("adaptive", {}).get("tier") == "XL" and stage in ("review", "qa")
            and assignment["work"].keys() - assignment["assignees"].keys()):
        raise ValueError("고위험 작업은 독립 검토 전에 모든 담당자 ID를 기록하세요.")
    if data["flow"] == "devops":
        if stage not in ("consult", "developer", "document", "review", "qa", "blocked", "stopped"):
            raise ValueError("DevOps 정책 검토와 로컬 구현 단계만 사용할 수 있습니다.")
        if stage in ("review", "qa") and assignment["work"].keys() - assignment["assignees"].keys():
            raise ValueError("독립 검토 전에 각 작업의 실제 담당자 ID를 기록하세요.")
    if data["flow"] == "release":
        if stage not in ("consult", "qa", "blocked", "stopped"):
            raise ValueError("릴리즈 준비와 검증 단계만 사용할 수 있습니다.")
        pinned = (previous or {}).get("candidate")
        candidate = data.get("candidate", pinned)
        if pinned and candidate != pinned:
            raise ValueError("릴리즈 후보가 변경되면 새 작업으로 검증하세요.")
        if stage == "qa" and assignment["work"].keys() - assignment["assignees"].keys():
            raise ValueError("독립 QA 전에 릴리즈 매니저의 실제 ID를 assignees에 기록하세요.")
        if stage == "qa" or candidate is not None:
            validate_candidate(candidate)
            assignment["candidate"] = candidate
    activities = assignment.get("activities", {})
    if data["flow"] == "standards" and stage == "planner" and "planning" not in activities.values():
        raise ValueError("기획자에게 배정한 product-plan 작업이 필요합니다.")
    if stage == "design" and not {"design", "system"}.intersection(activities.values()):
        raise ValueError("디자이너에게 배정한 design 작업이 필요합니다.")
    evidence_paths = set(paths)
    references = bind(data, previous or {}, assignment, evidence_paths)
    paths = paths + sorted(evidence_paths.difference(paths))
    gates = scenarios(activities)
    gates.update(assignment.get("adaptive", {}).get("checks", {}))
    gates.update(reference_checks(references.get("bindings", {})))
    if any(required.get(key, owner) != owner for key, owner in gates.items()):
        raise ValueError("업무별 자동 검증 조건의 담당 작업을 변경할 수 없습니다.")
    required = {**required, **gates}
    if previous and assignment.get("adaptive", {}).get("checks") and set(previous["paths"]) - set(paths):
        raise ValueError("위험·통합 검증의 기존 입력 경로를 유지하세요. 범위가 달라지면 새 작업으로 분리하세요.")
    if gates and stage in ("review", "qa") and activities.keys() - required.values():
        raise ValueError("혼합 작업의 각 담당 작업 ID에 검증 조건이 필요합니다.")
    if stage in ("review", "qa") and not required:
        raise ValueError("검증할 인수 조건을 지정하세요.")
    if previous and any(required.get(k) != v for k, v in previous["required"].items()):
        raise ValueError("재개할 때 기존 필수 시나리오와 작업 ID를 유지하세요.")
    readmes = {key for key, domain in assignment.get("work", {}).items() if domain == "readme"}
    if stage == "document" and not readmes:
        raise ValueError("문서 작성에는 readme 영역의 작업 ID가 필요합니다.")
    if stage in ("review", "qa") and readmes.difference(required.values()):
        raise ValueError("각 README 작업에 독립 검증 조건을 연결하세요.")
    if stage == "consult" and not assignment:
        raise ValueError("전문가 검토에는 작업 영역이 필요합니다.")
    developers = data.get("developers", [])
    if not isinstance(developers, list) or not all(has_text(d) for d in developers):
        raise ValueError("developers는 구현한 에이전트 ID 목록입니다.")
    developers = {actor.strip() for actor in developers + (previous or {}).get("developers", [])}
    assigned = assignment.get("assignees", {}).values()
    if data["mode"] == "change":
        developers.update(assigned)
    if stage == "review" and not developers:
        raise ValueError("리뷰할 변경의 작성자를 지정하세요.")
    analysts = data.get("analysts", [])
    if not isinstance(analysts, list) or not all(has_text(a) for a in analysts):
        raise ValueError("analysts는 진단에 참여한 에이전트 ID 목록입니다.")
    analysts = {actor.strip() for actor in analysts + (previous or {}).get("analysts", [])}
    if data["mode"] == "verify":
        analysts.update(assigned)
    if data["flow"] == "sre" and stage == "qa" and not analysts:
        raise ValueError("독립 검증 전에 진단 담당자의 ID를 기록하세요.")
    current = version(paths, assignment.get("candidate"))
    baseline = baselines(data, previous or {}, activities, current)
    return {"flow": data["flow"], "goal": data["goal"], "mode": data["mode"],
            "paths": paths, "next": stage, "required": required, "developers": sorted(developers),
            **assignment, **references, "analysts": sorted(analysts),
            "handoff": data["handoff"], "version": current, "baselines": baseline,
            "failure_history": previous.get("failure_history", []) if previous else [],
            "attempt": previous["attempt"] if previous else 1}


def record(db, job, state, stage, report):
    if stage != state["next"] or state["version"] != version(state["paths"], state.get("candidate")):
        raise ValueError("단계 또는 작업 파일이 바뀌었습니다. resume으로 다시 확인하세요.")
    actor = report.get("agent")
    # Saved jobs from older versions may still contain untrimmed participant IDs.
    excluded = [*state["developers"], *state.get("analysts", []), state.get("reviewer", "")]
    if not has_text(actor) or actor.strip() in {person.strip() for person in excluded}:
        raise ValueError("작성자·진단 담당자와 독립된 리뷰어·QA ID를 사용하세요.")
    actor = actor.strip()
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
    if state["flow"] == "sre":
        state["diagnosis"] = state["handoff"]
    if stage == "qa":
        state["verified"] = {check["id"]: check["evidence"] for check in report["checks"]
                             if check["status"] == "pass"}
        measurements = {}
        for check in report["checks"]:
            key = state["required"][check["id"]]
            if (state.get("activities", {}).get(key) == "performance" and
                    check["id"] == f"{key}/measurement" and check["status"] == "pass"):
                measurements[key] = check["sample"]["value"]
        if measurements:
            state["measurements"] = measurements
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


def historical(space, args):
    """Expose pre-link jobs without changing their original IDs, evidence or approval."""
    folder, separator, job = args.job.partition(":")
    if not separator:
        job = args.job
    rows = [(name, row) for name, row in space.previous("jobs", job)
            if not separator or name == folder]
    if not rows:
        if separator:
            raise ValueError("저장소:작업ID 형식은 이전 기록 조회에만 사용하세요.")
        return None
    if len(rows) != 1:
        raise ValueError("같은 ID의 이전 작업이 있습니다. 저장소:작업ID로 조회하세요.")
    if args.action not in ("resume", "brief"):
        raise ValueError("연결 전 기록은 읽기 전용입니다. 새 작업 ID를 사용하세요.")
    name, row = rows[0]
    state = json.loads(row["state"])
    current = version(state["paths"], state.get("candidate"), legacy=name)
    state.update(job=f"{name}:{job}", rev=row["rev"], stale=state["version"] != current,
                 paths=[space.path(f"{name}/{p}") for p in state["paths"]])
    result = brief(state, args.task) if args.action == "brief" else state
    return dict(result, legacy=True, repository=name)


def execute(db, args, space=None):
    db.execute("CREATE TABLE IF NOT EXISTS jobs (job TEXT PRIMARY KEY, rev INTEGER, state TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS failures
                  (job TEXT, stage TEXT, attempt INTEGER, paths TEXT, id TEXT,
                   cause TEXT, lesson TEXT, regression TEXT)""")
    if args.action == "list":
        jobs = []
        for job, rev, data in db.execute("SELECT * FROM jobs ORDER BY job"):
            state = json.loads(data)
            jobs.append({"job": job, "rev": rev, "next": state["next"], "goal": state["goal"]})
        if space:
            for name, row in space.previous("jobs"):
                state = json.loads(row["state"])
                jobs.append({"job": name + ":" + row["job"], "rev": row["rev"],
                             "next": state["next"], "goal": state["goal"], "legacy": True})
        return jobs
    if args.action == "recall":
        focus = [local_file(space.path(p) if space else p) for p in args.paths]
        matches = []
        for row in db.execute("SELECT * FROM failures ORDER BY rowid DESC"):
            item = dict(row)
            item["paths"] = json.loads(item["paths"])
            if any(Path(p).is_relative_to(base) for base in focus for p in item["paths"]):
                matches.append(item)
        if space:
            for name, item in space.previous("failures"):
                item["paths"] = [space.path(f"{name}/{p}") for p in json.loads(item["paths"])]
                if any(Path(p).is_relative_to(base) for base in focus for p in item["paths"]):
                    matches.append(dict(item, job=name + ":" + item["job"], legacy=True))
        return matches

    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT rev,state FROM jobs WHERE job=?", (args.job,)).fetchone()
    rev, state = (row["rev"], json.loads(row["state"])) if row else (0, None)
    if space and not row:
        legacy = historical(space, args)
        if legacy is not None:
            return legacy
    if not row and args.action != "save":
        raise ValueError("저장된 작업 ID를 찾을 수 없습니다.")
    if args.action in ("resume", "brief"):
        current = version(state["paths"], state.get("candidate"))
        resumed = dict(state, job=args.job, rev=rev, stale=state["version"] != current)
        return brief(resumed, args.task) if args.action == "brief" else resumed
    if args.rev != rev:
        raise ValueError(f"현재 rev는 {rev}입니다. 저장된 작업을 다시 읽으세요.")
    if state and state["next"] in ("done", "reported"):
        raise ValueError("종료된 작업입니다. 새 작업 ID를 사용하세요.")
    data = read_object(args.file)
    if args.action == "save":
        if space:
            data = space.prepare(data, saving=True)
            if state and set(state["adaptive"]["repositories"]) - set(data["repositories"]):
                raise ValueError("이전 인계의 저장소 범위를 유지하세요.")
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
    commands.add_parser("plan").add_argument("file", type=Path)
    packet = commands.add_parser("brief")
    packet.add_argument("job")
    packet.add_argument("task")
    for action in ("save", "review", "qa"):
        command = commands.add_parser(action)
        command.add_argument("job")
        command.add_argument("file", type=Path)
        command.add_argument("--rev", type=int, required=True)
    args = parser.parse_args()
    try:
        if hasattr(args, "file"):
            args.file = args.file.resolve()
        space = workspace.enter()
        if args.action == "plan":
            data = read_object(args.file)
            result = plan(space.prepare(data) if space else data)
        else:
            with database() as db:
                result = execute(db, args, space)
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
