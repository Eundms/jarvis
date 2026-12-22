"""Policy checks inside the deployment transaction. One shared staging slot."""
import json
from pathlib import Path
import re

from branches import VERSION, check, policy
from release_scope import qa_config

POLICY = Path(".jarvis/policy.json")


def configure(db, state, release):
    if not POLICY.exists():
        return
    p = policy(POLICY)
    stages = [s["name"] for s in state["environments"]]
    qa_config(p)
    check(stages == p["environments"],
          "설정한 QA 검증 후 지정된 운영 환경으로만 승격할 수 있습니다.")
    candidate = state["candidate"]
    version, rc = candidate["product_version"], candidate["rc"]
    check(re.fullmatch(VERSION, version) and re.fullmatch(re.escape(version) + r"-rc\.[1-9][0-9]*", rc),
          "제품 버전과 RC 번호를 확인하세요.")
    components = candidate["components"]
    check(components.keys() == p["components"].keys(), "구성 요소가 정책과 다릅니다.")
    for key, item in components.items():
        prefix = "git:" if p["components"][key] == "gitops" else "sha256:"
        check(item["artifact"].startswith(prefix), f"{key} 고정 아티팩트 형식 오류")
    for (raw,) in db.execute("SELECT state FROM deployments"):
        other = json.loads(raw)
        if "policy" not in other:
            continue
        first, last = other["environments"]
        check(first["state"] in {"failed", "cancelled", "rolled_back"} or
              last["state"] in {"verified", "cancelled", "rolled_back"}, "다른 후보가 QA 환경을 점유하고 있습니다.")
        old = other["candidate"]
        if old["product_version"] == version:
            check(last["state"] not in {"verified", "rolled_back"} and
                  int(rc.split(".")[-1]) > int(old["rc"].split(".")[-1]), "출시 버전 또는 RC 번호 재사용 금지")
    if "github" in p:
        check(all(items.get("branch") for name, items in components.items() if name != "gitops"),
              "release_ops.py candidate로 구성 요소의 원격 브랜치를 고정하세요.")
    state["policy"] = p
    state["participants"] = [*release["assignees"].values(), *release.get("analysts", []),
                             *release.get("developers", [])]


def guard(state, index, event):
    if "policy" not in state:
        check(not POLICY.exists(), "정책 적용 전 계획은 재등록하세요.")
        return
    check(policy(POLICY) == state["policy"], "정책이 변경되었습니다.")
    if "github" in state["policy"]:
        import workspace
        import release_ops
        space = workspace.current()
        check(space, "등록된 워크스페이스가 필요합니다.")
        if qa_config(state["policy"])["provider"] != "github-actions" or event["action"] not in {"approve", "start"} or index == 1:
            evidence = release_ops.check_staging(space, state["policy"], state["candidate"])
            if evidence:
                if "qa_checks" in state:
                    check(state["qa_checks"] == evidence, "CI 검증 실행 변경, 재검증 필요")
                state["qa_checks"] = evidence
        release_ops.verify_sources(space, state["policy"], state["candidate"],
                                   production=index == 1 and event["action"] in {"start", "verify"},
                                   applied=index == 1 and event["action"] == "verify")
    if index == 1:
        check(state["environments"][0]["state"] == "verified", "독립 QA가 필요합니다.")
    if event["action"] == "qa-pass":
        check(index == 0, "QA 환경에서만 QA를 판정합니다.")
        actor = event["actor"].strip().casefold()
        excluded = state["participants"] + [e["actor"] for e in state["history"] if e["action"] == "start"]
        check(actor not in {a.strip().casefold() for a in excluded}, "개발·배포 참여자와 독립된 QA가 필요합니다.")
        for field in ("acceptance", "regression"):
            report = event.get(field)
            check(isinstance(report, str) and report.strip(), f"{field} 검증 근거가 필요합니다.")
