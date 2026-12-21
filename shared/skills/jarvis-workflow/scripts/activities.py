"""Select reusable steps independently of a task's implementation owner."""
import math
import re
from typing import NamedTuple


class Profile(NamedTuple):
    steps: tuple[str, ...]
    checks: tuple[str, ...] = ()
    advisor: str | None = None


# Each delivery policy has its own work domain, skill and independent QA cases.
DEVOPS = {
    "branch-strategy": Profile(("branch-strategy",), ("bases", "integration")),
    "pr-policy": Profile(("pr-policy",), ("protection", "merge"), "security"),
    "jenkins": Profile(("jenkins",), ("environments", "promotion")),
    "jira-version": Profile(("jira-version",), ("identity", "issues"), "release-manager"),
    "release-notes": Profile(("release-notes",), ("range", "traceability"), "release-manager"),
    "deployment-procedure": Profile(("deployment-procedure",), ("rollout", "rollback"), "sre"),
    "codex-rules": Profile(("codex-rules",), ("scope", "commands")),
}

# Feature, fix and documentation keep the scenario IDs from the original flow.
PROFILES = {
    **DEVOPS,
    "feature": Profile(("code-analysis",)),
    "fix": Profile(("code-analysis",)),
    "refactor": Profile(("code-analysis", "characterize", "refactor-plan", "refactor"),
                        ("behavior", "structure")),
    "performance": Profile(("code-analysis", "characterize", "benchmark", "optimize", "benchmark"),
                           ("behavior", "measurement"), "performance"),
    "debt": Profile(("code-analysis", "characterize", "refactor-plan", "refactor"),
                    ("behavior", "debt"), "tech-lead"),
    "security": Profile(("code-analysis", "harden"), ("protection", "regression"), "security"),
    "design": Profile(("ui-design",), ("states", "system")),
    "planning": Profile(("product-spec",), ("intent", "acceptance")),
    "system": Profile(("design-system",), ("tokens", "components")),
    "documentation": Profile(("readme",)),
    "release": Profile(("release",), ("candidate", "scope", "compatibility", "acceptance",
                                    "rollout", "rollback")),
}
MAINTENANCE = {"refactor", "performance", "debt", "security"}
BASELINED = {"refactor", "performance", "debt"}
DEVELOPMENT = {"feature", "fix"} | MAINTENANCE
CAPABILITIES = {
    "frontend": DEVELOPMENT,
    "backend": DEVELOPMENT,
    "dba": DEVELOPMENT,
    "devops": {"fix"} | MAINTENANCE | set(DEVOPS),
    "cloud": {"fix"} | MAINTENANCE,
    "designer": {"design", "system"},
    "planner": {"planning"},
    "documentation": {"documentation"},
    "release-manager": {"release"},
}


def steps(activity):
    return ["jarvis-" + step for step in (*PROFILES[activity].steps, "verify")]


def select(data, old, work, owners, advisors):
    requested = data.get("activities", {})
    if not isinstance(requested, dict) or requested.keys() - owners.keys():
        raise ValueError("activities에는 등록된 작업 ID만 사용하세요.")
    flow = data["flow"]
    activities = dict(old.get("activities", {}))
    for task, role in owners.items():
        default = {"design": "design", "readme": "documentation", "release": "release",
                   "product-plan": "planning", "design-system": "system"}.get(work[task])
        if role in ("frontend", "backend", "dba"):
            default = {"feature": "feature", "issue": "fix"}.get(flow)
        if work[task] in DEVOPS:
            default = work[task]
        activity = requested.get(task, activities.get(task, default))
        if activity is None and task not in requested and flow != "maintenance":
            continue
        if not isinstance(activity, str) or activity not in CAPABILITIES.get(role, set()):
            raise ValueError(f"{task}의 {role} 담당자가 수행할 수 없는 업무 유형입니다.")
        if (activity in DEVOPS or work[task] in DEVOPS) and activity != work[task]:
            raise ValueError("DevOps 작업 영역과 업무 유형이 일치해야 합니다.")
        if role in ("designer", "planner") and activity != default:
            raise ValueError("화면 설계와 프로젝트 기준 편집은 별도 작업입니다.")
        if task in activities and activity != activities[task]:
            raise ValueError("이전 업무 유형을 유지하고 다른 목표는 새 작업 ID로 추가하세요.")
        if flow == "maintenance" and activity not in MAINTENANCE | {"documentation"}:
            raise ValueError("유지보수 작업에는 refactor, performance, debt, security를 사용하세요.")
        activities[task] = activity
        advisor = PROFILES[activity].advisor
        if advisor:
            advisors.add(advisor)
    if flow == "maintenance" and not MAINTENANCE.intersection(activities.values()):
        raise ValueError("유지보수 대상과 업무 유형을 지정하세요.")
    return activities


def scenarios(activities):
    if not isinstance(activities, dict) or any(
            not isinstance(v, str) or v not in PROFILES for v in activities.values()):
        raise ValueError("업무 유형을 확인하세요.")
    return {f"{key}/{suffix}": key for key, activity in activities.items()
            for suffix in PROFILES[activity].checks}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_candidate(candidate):
    """A release identifies both the source and the exact deployable for each component."""
    if (not isinstance(candidate, dict) or not text(candidate.get("product_version"))
            or not text(candidate.get("rc")) or not isinstance(candidate.get("components"), dict)
            or not candidate["components"]):
        raise ValueError("제품 버전(product_version), 후보(rc), 구성 요소(components)가 필요합니다.")
    for name, item in candidate["components"].items():
        if not text(name) or not isinstance(item, dict):
            raise ValueError("구성 요소별 이름과 릴리즈 입력이 필요합니다.")
        commit, artifact = item.get("commit"), item.get("artifact")
        if (not text(commit) or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", commit)
                or not commit.strip("0")):
            raise ValueError(f"{name}의 전체 Git 커밋 SHA가 필요합니다.")
        if artifact != "git:" + commit and (
                not text(artifact) or not re.fullmatch(r"sha256:(?!0{64}$)[0-9a-f]{64}", artifact)):
            raise ValueError(f"{name}의 아티팩트 다이제스트 또는 같은 Git 커밋이 필요합니다.")


def number(value):
    return (type(value) is int or type(value) is float and math.isfinite(value)) and value >= 0


def observation(key, activity, entry):
    if not isinstance(entry, dict):
        raise ValueError(f"{key}의 변경 전 근거를 확인하세요.")
    fields = ["behavior", "evidence"]
    extra = []
    if activity == "performance":
        fields += ["metric", "unit", "conditions"]
        extra = ["direction", "value", "target"]
        if entry.get("direction") not in ("lower", "higher") or not number(entry.get("value")):
            raise ValueError(f"{key}의 direction과 유한한 측정값이 필요합니다.")
        if "target" in entry and not number(entry["target"]):
            raise ValueError(f"{key}의 수치 목표를 확인하세요.")
    else:
        fields += ["problem", "goal"]
    if not all(text(entry.get(field)) for field in fields):
        raise ValueError(f"{key}의 변경 전 근거를 확인하세요: {fields}")
    return {field: entry[field] for field in fields + extra if field in entry}


def baselines(data, old, activities, version):
    """Freeze pre-change observations across retries. Never accept a new baseline at review."""
    saved = dict(old.get("baselines", {}))
    stage = data["next"]
    needed = {key for key, activity in activities.items() if activity in BASELINED}
    incoming = data.get("baselines", {})
    if not isinstance(incoming, dict) or incoming.keys() - needed:
        raise ValueError("해당 업무의 작업 ID별 기준값을 지정하세요.")
    for key, entry in incoming.items():
        item = observation(key, activities[key], entry)
        if key in saved:
            if saved[key] != dict(item, version=entry.get("version", saved[key]["version"])):
                raise ValueError(f"{key}의 기존 기준값을 바꿀 수 없습니다.")
            continue
        if stage != "baseline":
            raise ValueError("변경 전 baseline 단계에서 기준값을 기록하세요.")
        saved[key] = dict(item, version=version)
    if stage == "baseline" and not needed:
        raise ValueError("기준값을 기록할 업무가 없습니다.")
    if stage in ("baseline", "developer", "review", "qa") and needed - saved.keys():
        raise ValueError(f"변경 전 기준값 누락: {sorted(needed - saved.keys())}")
    return saved


def check_result(state, check):
    """A passing QA claim must agree with the recorded baseline."""
    key = state["required"][check["id"]]
    activity = state.get("activities", {}).get(key)
    if activity == "release" and check["id"] == f"{key}/candidate":
        candidate = state.get("candidate")
        validate_candidate(candidate)
        if (check.get("candidate") != candidate or
                check["expected"] != candidate["rc"] or check["actual"] != candidate["rc"]):
            raise ValueError("QA가 확인한 후보 버전과 구성 요소가 릴리즈 기록과 일치해야 합니다.")
    if activity not in BASELINED:
        return
    saved = state.get("baselines")
    before = observation(key, activity, saved.get(key) if isinstance(saved, dict) else None)
    if check["id"] == f"{key}/behavior":
        if check["expected"] != before["behavior"] or check["actual"] != before["behavior"]:
            raise ValueError(f"{key} 기존 동작과 다르면 통과할 수 없습니다.")
    elif activity in ("refactor", "debt") and check["id"] in (f"{key}/structure", f"{key}/debt"):
        if check["expected"] != before["goal"] or check["actual"] == before["problem"]:
            raise ValueError(f"{key}의 개선 목표와 관찰 결과를 확인하세요.")
    elif activity == "performance" and check["id"] == f"{key}/measurement":
        sample = check.get("sample")
        if (not isinstance(sample, dict) or not number(sample.get("value")) or
                any(sample.get(k) != before[k] for k in ("metric", "unit", "conditions"))):
            raise ValueError(f"{key}의 동일 지표·단위·조건에서 얻은 측정값이 필요합니다.")
        value = sample["value"]
        lower = before["direction"] == "lower"
        improved = value < before["value"] if lower else value > before["value"]
        target = before.get("target", value)
        if not improved or (value > target if lower else value < target):
            raise ValueError(f"{key} 개선 또는 수치 목표에 미달했습니다. 실패로 보고하세요.")
