"""Match an independent QA report to the coordinator's work assignments."""
import argparse
import json
from pathlib import Path

from activities import check_result, scenarios
from standards import checks as reference_checks
from team import validate_assignees, validate_owners


OWNERS = {
    "requirement": "planner",
    "design": "architect",
    "implementation": "developer",
    "test": "qa",
}
MAX_ATTEMPTS = 3


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def failure_key(version, check):
    return [version, check["id"], check["cause"], check["expected"].strip(),
            check["actual"].strip(), check["evidence"].strip()]


def route(task, report):
    mode = task.get("mode")
    attempt = task.get("attempt")
    if mode not in ("verify", "change") or type(attempt) is not int or attempt < 1:
        raise ValueError("mode와 양의 정수 attempt가 필요합니다.")
    if not has_text(task.get("version")) or task["version"] != report.get("version"):
        raise ValueError("QA와 작업의 검증 대상 버전이 일치해야 합니다.")
    required = task.get("required")
    if not isinstance(required, dict) or not required or not all(
        has_text(key) and has_text(owner) for key, owner in required.items()
    ):
        raise ValueError("required에 필수 시나리오와 담당 작업 ID를 지정하세요.")

    gates = scenarios(task.get("activities", {}))
    gates.update(task.get("adaptive", {}).get("checks", {}))
    references = reference_checks(task.get("bindings", {}))
    gates.update(references)
    if any(required.get(key) != owner for key, owner in gates.items()):
        raise ValueError("업무별 필수 검증 조건이 누락됐습니다.")
    owners = task.get("owners", {})
    if "owners" in task:
        validate_owners(owners, required, mode)
    assignees = task.get("assignees", {})
    validate_assignees(assignees, owners)
    checks = report.get("checks")
    if not isinstance(checks, list):
        raise ValueError("QA 결과 checks 배열이 필요합니다.")
    remaining = set(required)
    assignments = {}
    blocked = {}
    for check in checks:
        if not isinstance(check, dict) or not has_text(check.get("id")):
            raise ValueError("시나리오 ID가 필요합니다.")
        key = check["id"]
        if key not in remaining:
            raise ValueError(f"중복 또는 미배정 시나리오: {key}")
        remaining.remove(key)
        status = check.get("status")
        if status not in ("pass", "fail", "not_run") or not has_text(check.get("evidence")):
            raise ValueError(f"{key} 판정과 증거가 필요합니다.")
        if status == "not_run":
            blocked[key] = "not_run"
            continue
        if not has_text(check.get("expected")) or not has_text(check.get("actual")):
            raise ValueError(f"{key} 기대값과 관찰값이 필요합니다.")
        if status == "pass":
            if key in references:
                ref = key.rsplit("/", 1)[1]
                if ref not in check["evidence"] or not check["evidence"].replace(ref, "").strip():
                    raise ValueError(f"{key}의 근거에 기준 ID와 실제 확인 결과를 포함하세요.")
            if task.get("next") != "review":
                check_result(task, check)
            continue
        cause = check.get("cause")
        if not has_text(cause) or cause not in (*OWNERS, "unknown"):
            raise ValueError(f"{key} 실패 원인 분류를 확인하세요.")
        if mode == "verify" or cause == "unknown":
            blocked[key] = cause
        elif failure_key(task["version"], check) in task.get("failure_history", []):
            blocked[key] = "repeated_failure"
        elif attempt >= MAX_ATTEMPTS:
            blocked[key] = "retry_limit"
        else:
            role = OWNERS[cause]
            if cause == "implementation" or (cause == "design" and owners.get(required[key]) == "designer"):
                role = owners.get(required[key], role)
            assignments.setdefault((required[key], role), []).append(key)

    if remaining:
        raise ValueError(f"필수 시나리오 결과 누락: {sorted(remaining)}")
    decision = "passed"
    if assignments:
        decision = "reassign"
    elif blocked:
        decision = "report" if mode == "verify" else "blocked"
    handoffs = []
    for (task_id, role), ids in assignments.items():
        item = {"task": task_id, "role": role, "ids": ids}
        if task_id in assignees and owners[task_id] == role:
            item["agent"] = assignees[task_id]
        handoffs.append(item)
    return {"decision": decision, "assignments": handoffs, "blocked": blocked}


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}에 JSON 객체가 필요합니다.")
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        result = route(read_object(args.task), read_object(args.report))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))
