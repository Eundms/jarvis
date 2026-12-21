"""Choose the smallest safe handoff for scoped work. No network or external writes."""
import re

from activities import text


# A signal can increase the scope. A caller cannot force a lower tier.
RISK_ROLES = {
    "auth": ("security",),
    "payment": ("security",),
    "privacy": ("security",),
    "production-data": ("dba", "sre"),
    "migration": ("dba",),
    "architecture": ("architect", "tech-lead"),
    "production": ("sre", "devops"),
}
PATTERNS = {
    "auth": r"인증|인가\s*(정책|검사|변경)|권한|로그인|\b(auth(?:entication|orization)?|oauth2?|login|permissions?|rbac|jwt)\b",
    "payment": r"결제|환불|정산|\b(payments?|billing|refunds?)\b",
    "privacy": r"개인\s*정보|민감\s*정보|\b(pii|privacy|personal data)\b",
    "production-data": r"(운영|실서버|프로덕션)\s*(데이터|DB)|\bprod(?:uction)?[ ./-]+(data|db|database)\b",
    "migration": r"마이그레이션|데이터\s*이행|스키마\s*변경|\bmigrations?\b",
    "architecture": r"아키텍처|시스템\s*구조\s*변경|\b(architecture|breaking change)\b",
    "production": r"(운영|실서버|프로덕션)\s*(배포|롤백)|\b(prod|production)\b",
}
SMALL = r"오타|맞춤법|띄어쓰기|\b(typos?|spelling)\b"
MIXED = r"기능|추가|구현|로직|이벤트|동작|삭제|리팩터링|\b(add|logic|feature|refactor|delete|behavior)\b"
LEVELS = ("S", "M", "L", "XL", "Incident")


def names(data, key):
    values = data.get(key, [])
    if not isinstance(values, list) or not all(text(item) for item in values):
        raise ValueError(f"{key}에는 문자열 목록이 필요합니다.")
    return {item.strip() for item in values}


def impact(data, assignment, previous):
    old = previous.get("adaptive", {})
    risks = names(data, "risks") | set(old.get("risks", []))
    if risks - RISK_ROLES.keys():
        raise ValueError(f"risks 값을 확인하세요: {sorted(RISK_ROLES)}")
    repos = names(data, "repositories") | set(old.get("repositories", []))
    domains = set(assignment.get("work", {}).values())
    if domains & {"migration", "schema"}:
        risks.add("migration")
    if "access" in assignment.get("signals", []):
        risks.add("auth")
    # Include camelCase identifiers and path boundaries. Never persist the raw input here.
    inputs = [data["goal"], *data.get("paths", [])]
    for value in inputs:
        words = re.sub(r"([a-z])([A-Z])", r"\1 \2", value).replace("_", " ")
        risks.update(name for name, pattern in PATTERNS.items() if re.search(pattern, words, re.I))
    return sorted(risks), sorted(repos)


def classify(data, assignment, risks, repos):
    flow = data["flow"]
    work = assignment.get("work", {})
    if flow == "sre":
        return "Incident", "읽기 전용 운영 진단"
    if risks:
        return "XL", "위험 신호 우선"
    if len(repos) > 1:
        return "L", "여러 저장소"
    if flow in {"feature", "release"}:
        return "L", "신규 기능 또는 릴리즈 후보"
    if len(set(assignment.get("owners", {}).values())) > 1 or "cross-module" in assignment.get("signals", []):
        return "L", "직군 또는 모듈 간 인계"
    if (flow in {"issue", "docs"} and len(work) == 1 and not assignment["signals"]
            and set(work.values()) <= {"ui", "web", "readme"}
            and assignment["activities"].get(next(iter(work))) in {"fix", "documentation"}
            and 0 < len(set(data.get("paths", []))) <= 2 and re.search(SMALL, data["goal"], re.I)
            and not re.search(MIXED, data["goal"], re.I)):
        return "S", "단일 화면·문서의 국소적인 문구 교정"
    return "M", "일반 작업"


def ticket_plan(tier, groups, mode):
    if mode != "change":
        return {"action": "none"}
    steps = {
        "S": ["수정 및 검증"],
        "M": ["변경", "회귀 확인"],
        "L": ["계약·의존성 확인", "구현", "통합 검증"],
        "XL": ["영향·복구 계획", "변경", "위험별 검증", "복구 가능성 확인"],
    }
    return {"action": "reuse-or-create", "tasks": groups, "subtasks": steps[tier]}


def risk_checks(old, risks, repos, owners):
    checks = dict(old.get("checks", {}))
    # A new related task must not silently move a previously assigned check.
    assigned = {key.rsplit("/", 1)[-1] for key in checks}
    pending = set(risks)
    if len(repos) > 1:
        pending.add("integration")
    fallback = next((key for key, role in owners.items() if role != "documentation"),
                    next(iter(owners)))
    for risk in sorted(pending - assigned):
        preferred = RISK_ROLES.get(risk, ())
        target = next((key for key, role in owners.items() if role in preferred), fallback)
        checks[f"{target}/risk/{risk}"] = target
    return checks


def adapt(data, assignment, previous):
    """Derive staffing, ticket granularity and mandatory QA checks before dispatch."""
    old = previous.get("adaptive", {})
    risks, repos = impact(data, assignment, previous)
    if not assignment:
        if risks or repos:
            raise ValueError("영향 범위를 확인하려면 work로 담당 작업을 지정하세요.")
        return  # Legacy or unscoped planning handoff.
    tier, reason = classify(data, assignment, risks, repos)
    if old and LEVELS.index(tier) < LEVELS.index(old["tier"]):
        tier, reason = old["tier"], "이전 인계의 등급 유지"
    owners, team = assignment["owners"], assignment["team"]
    groups = {}
    for key, owner in owners.items():
        groups.setdefault(owner, []).append(key)
    advisors = set(team["advisors"])
    if tier == "S":
        # A spelling correction does not require UI design or a separate reproduction pass.
        team["lead"] = next(iter(groups))
        advisors.discard("designer")
    for risk in risks:
        advisors.update(RISK_ROLES[risk])
    if len(repos) > 1:
        advisors.add("architect")
    team["advisors"] = sorted(advisors.difference(groups, {team["lead"]}))

    assignment["adaptive"] = {
        "tier": tier, "reason": reason, "risks": risks, "repositories": repos,
        "checks": risk_checks(old, risks, repos, owners),
        "groups": groups, "jira": ticket_plan(tier, groups, data["mode"]),
        "independent": ["review", "qa"] if data["mode"] == "change" else ["qa"],
    }


def brief(state, task):
    """Keep the task packet short. Full review/QA still uses the original state."""
    if task not in state.get("work", {}):
        raise ValueError("등록된 작업 ID를 확인하세요.")
    ids = [k for k, owner in state["required"].items() if owner == task]
    return {**{k: state[k] for k in ("job", "rev", "version", "stale", "mode", "flow",
                                      "goal", "next", "handoff", "paths", "attempt")},
            "task": task, "domain": state["work"][task], "owner": state["owners"][task],
            "agent": state.get("assignees", {}).get(task), "required": ids,
            "skills": state.get("skills", {}).get(task, []),
            "tier": state.get("adaptive", {}).get("tier"),
            "risks": state.get("adaptive", {}).get("risks", []),
            "bindings": state.get("bindings", {}).get(task, []),
            "findings": [f for f in state.get("findings", []) if f["id"] in ids]}
