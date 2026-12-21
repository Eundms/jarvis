"""Resolve scoped tasks and observed signals into Jarvis role assignments."""
import json

from activities import CAPABILITIES, DEVOPS, select, steps

# The coordinator interprets the request. The registry never guesses from filenames
# or ticket prefixes, and never grants access to a live environment.
DOMAINS = {
    **{domain: ("devops",) for domain in DEVOPS},
    "ui": ("frontend", "designer"),
    "design": ("designer",),
    "product-plan": ("planner",),
    "design-system": ("designer",),
    "web": ("frontend",),
    "api": ("backend",),
    "service": ("backend",),
    "query": ("backend", "dba"),
    "schema": ("dba",),
    "migration": ("dba",),
    "gitops": ("devops",),
    "cloud": ("cloud",),
    "health": ("sre",),
    "db-health": ("dba",),
    "readme": ("documentation",),
    "release": ("release-manager",),
}
SIGNALS = {
    "user-flow": "designer",
    "cross-module": "tech-lead",
    "contract": "architect",
    "requirements": "planner",
    "browser": "frontend",
    "application": "backend",
    "database": "dba",
    "deployment": "devops",
    "provider": "cloud",
    "access": "security",
    "reliability": "sre",
    "incident": "sre",
    "bottleneck": "performance",
    "spend": "cost",
    "usage": "documentation",
}
READ_ONLY = {"health", "db-health", "release"}
# Deployment records reuse an approved release job without reopening the QA verdict.
DEPLOYMENT_TEAM = {"lead": "devops", "advisors": ["release-manager", "qa", "sre"]}
IMPLEMENTERS = {roles[0] for domain, roles in DOMAINS.items() if domain not in READ_ONLY}
LEADS = {"sre": "sre", "feature": "planner", "issue": "qa", "infra": "architect",
         "docs": "documentation", "design": "designer", "maintenance": "tech-lead",
         "standards": "planner", "release": "release-manager", "devops": "devops"}


def validate_owners(owners, required, mode):
    allowed = IMPLEMENTERS if mode == "change" else IMPLEMENTERS | {"sre", "release-manager"}
    if (not isinstance(owners, dict) or set(required.values()) - owners.keys()
            or any(not isinstance(role, str) or role not in allowed for role in owners.values())):
        raise ValueError("필수 작업별로 실행 모드에 맞는 담당 직군이 필요합니다.")


def validate_assignees(assignees, owners):
    if (not isinstance(assignees, dict) or assignees.keys() - owners.keys()
            or not all(isinstance(actor, str) and actor.strip() for actor in assignees.values())):
        raise ValueError("assignees에는 배정한 작업 ID와 실제 담당자 ID가 필요합니다.")


def assign(data, previous, required):
    flow, mode = data["flow"], data["mode"]
    old = previous or {}
    work = data.get("work", old.get("work"))
    signals = data.get("signals", old.get("signals", []))
    if flow == "sre" and mode != "verify":
        raise ValueError("운영 진단은 verify 전용입니다.")
    if "work" not in data and "work" not in old and flow not in (
            "sre", "docs", "maintenance", "design", "standards", "release", "devops"):
        if signals or "owners" in data or "assignees" in data or "activities" in data:
            raise ValueError("직군 배정에는 work가 필요합니다.")
        return {}  # Legacy handoffs and early planning before work is scoped.
    if (not isinstance(work, dict) or not work or
            not all(isinstance(k, str) and k.strip() and isinstance(v, str) and v in DOMAINS
                    for k, v in work.items())):
        raise ValueError(f"work에 작업 ID와 작업 영역을 지정하세요: {sorted(DOMAINS)}")
    if not isinstance(signals, list) or not all(isinstance(s, str) and s in SIGNALS for s in signals):
        raise ValueError(f"signals에는 확인한 근거의 종류를 지정하세요: {sorted(SIGNALS)}")
    if "incident" in signals and flow != "sre":
        raise ValueError("진행 중인 장애는 sre 플로우에서 읽기 전용으로 진단하세요.")
    if mode == "change" and READ_ONLY.intersection(work.values()):
        raise ValueError("운영 진단과 릴리즈 검증은 변경 작업과 분리하세요.")
    domains = set(work.values())
    if flow == "devops":
        if not domains.intersection(DEVOPS) or domains.difference(DEVOPS, {"readme"}):
            raise ValueError("DevOps 업무와 관련 README 작업만 함께 지정하세요.")
    elif domains.intersection(DEVOPS):
        raise ValueError("DevOps 정책과 자동화는 devops 플로우의 별도 작업으로 지정하세요.")
    if flow == "release" and (len(work) != 1 or "release" not in work.values()):
        raise ValueError("릴리즈 후보 하나에 release 작업 ID 하나를 지정하세요.")
    if flow != "release" and "release" in work.values():
        raise ValueError("릴리즈 검증은 release 플로우에서 진행하세요.")
    if flow == "docs" and set(work.values()) != {"readme"}:
        raise ValueError("문서화 플로우에서는 README 작업만 배정하세요.")
    if flow == "design" and set(work.values()) != {"design"}:
        raise ValueError("디자인 전용 플로우에는 design 작업만 배정하세요.")
    standards = {"product-plan", "design-system"}
    if flow == "standards" and not set(work.values()) <= standards:
        raise ValueError("프로젝트 기준 정리와 제품 구현을 분리하세요.")
    if flow != "standards" and standards.intersection(work.values()):
        raise ValueError("프로젝트 기준 변경은 standards 플로우로 진행하세요.")
    if any(work.get(k) != v for k, v in old.get("work", {}).items()):
        raise ValueError("이전 작업 영역을 유지하고 추가 범위는 새 작업 ID로 지정하세요.")
    owners = {task: DOMAINS[domain][0] for task, domain in work.items()}
    validate_owners(owners, required, mode)
    if "owners" in data and data["owners"] != owners:
        raise ValueError("owners는 work에서 계산됩니다.")
    assignees = data.get("assignees", {})
    validate_assignees(assignees, owners)
    assignees = {**old.get("assignees", {}), **assignees}
    assignees = {task: actor.strip() for task, actor in assignees.items()}
    advisors = {SIGNALS[s] for s in signals}
    for domain in work.values():
        advisors.update(DOMAINS[domain][1:])
    activities = select(data, old, work, owners, advisors)
    lead = LEADS.get(flow)
    if flow == "standards" and lead not in owners.values():
        lead = "designer"
    if flow == "maintenance" and lead not in advisors:
        lead = next(owners[key] for key in work if work[key] != "readme")
    advisors.difference_update({lead, *owners.values()})
    return {"work": work, "signals": sorted(set(signals)), "owners": owners, "assignees": assignees,
            "activities": activities, "skills": {k: steps(v) for k, v in activities.items()},
            "team": {"lead": lead, "advisors": sorted(advisors)}}


if __name__ == "__main__":
    print(json.dumps({role: {name: steps(name) for name in sorted(names)}
                      for role, names in CAPABILITIES.items()}, indent=2))
