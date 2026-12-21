---
name: jarvis-deployment
description: QA를 통과한 릴리즈의 환경별 배포를 관리한다. DevOps가 승인 근거와 실제 적용 버전, 배포 후 상태, 다음 환경으로 진행할 조건과 롤백 이력을 확인한다.
---

# 환경별 배포 관리

[통합 진입점](../jarvis-workflow/SKILL.md)에서 [배포 담당과 협력 역할](../jarvis-workflow/references/dispatch.md#배포-관리)을 확인한다. 조율자는 [deployment.py](../jarvis-workflow/scripts/deployment.py)로 현재 체크아웃의 이력을 조회하고 기록한다. 이 도구는 외부 배포 시스템을 조작하거나 승인자의 신원을 인증하지 않는다.

## 조회와 인계

설치한 프로젝트 루트에서 실행한다. Claude Code는 경로의 `.agents`를 `.claude`로 바꾼다. `REL-21`은 예시 릴리즈 작업 ID다.

```sh
D=.agents/skills/jarvis-workflow/scripts/deployment.py
python3 -B "$D" list
python3 -B "$D" status REL-21
```

`list`는 등록된 계획을 요약한다. `status`는 지정한 작업의 이력(`history`)과 검증 입력 변경 여부(`stale`)를 보여 준다. 각 환경에서 현재 상태(`state`), 지금 기록할 수 있는 이벤트(`recordable`), 검증 입력 변경이나 앞선 환경 미완료 등 진행을 막는 사유(`promotion_blocker`)를 확인한다.

현황만 요청하면 새 계획이나 이벤트를 기록하지 않는다. 마지막 기록과 실제 배포 시스템에서 확인한 결과를 구분한다. 관측 자료가 없으면 최신 상태는 미확인으로 보고한다.

## 배포 계획 등록

1. [릴리즈 작업](../jarvis-release/SKILL.md#독립-qa-판정)을 `python3 -B .agents/skills/jarvis-workflow/scripts/memory.py resume REL-21`로 확인한다. `next`가 `done`, QA 판정이 `passed`, `stale`이 거짓인 동일 후보만 계획을 등록한다. 후보가 없거나 변경됐다면 릴리즈 매니저에게 돌려보낸다.
2. DevOps가 프로젝트의 실제 환경 순서, 직전 배포와 복구 절차를 확인한다. DB 이행처럼 되돌리기 어려운 변경은 복구 수단과 책임자를 먼저 확인한다. SRE와 함께 관찰할 지표·시간·중단 조건을 정한다.
3. 아래 `plan.json` 예시의 `version`을 릴리즈 작업의 해시로 바꾸고 각 환경의 실측 기준을 넣는다. `previous`는 직전 배포의 `git:<전체 커밋 SHA>` 또는 `sha256:<64자리 다이제스트>`다. 첫 배포에만 `"none"`을 쓰고 최초 적용을 해제할 방법을 `recovery`에 적는다.

```json
{
  "version": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "environments": [
    {"name": "staging", "previous": "none", "health": "로그인·조회 성공", "stop": "로그인 실패", "recovery": "첫 배포 리소스 제거 후 기존 경로 확인"},
    {"name": "prod", "previous": "git:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "health": "5분간 오류율 1% 미만", "stop": "5분간 오류율 1% 이상", "recovery": "직전 선언 복원 후 로그인과 오류율 확인"}
  ]
}
```

`python3 -B "$D" plan REL-21 plan.json`으로 계획을 등록한다. 각 환경은 `pending`으로 시작하며 배포 기록의 첫 `rev`는 1이다. 계획이나 QA 통과만으로 배포를 승인할 수 없다.

## 승인과 적용 결과 기록

환경마다 지시받은 범위와 외부 승인 근거를 확인한다. 조율자만 대상 환경과 후보에 명시적으로 허용된 작업을 실행한다. 배포와 롤백은 각각 권한을 확인한다. 기록할 때는 아래 예시를 실제 확인한 사실로 교체하고 비밀값·원문 로그를 제외한다.

```json
{"version":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","environment":"staging","action":"approve","actor":"담당자 ID","evidence":"대상 후보와 환경이 명시된 승인 기록 링크"}
```

`python3 -B "$D" record REL-21 event.json --rev 1`로 첫 이벤트를 기록한다. 매번 위의 다섯 필드와 해당 단계의 추가 필드만 제출한다. `version`은 릴리즈 작업 해시로 고정하고 `--rev`에는 직전 응답의 배포 `rev`를 쓴다. 충돌하면 `status`와 실제 실행 이력을 대조해 중복 기록·재실행을 피한다.

| `action` | 필요한 근거와 추가 입력 |
|---|---|
| `approve` → `start` | 해당 환경의 승인을 기록한다. 실제 적용 시작 시 배포 시스템의 실행 ID와 대상 전체 `candidate`를 제출한다. |
| `verify` | 적용된 모든 컴포넌트의 커밋·아티팩트를 직접 확인해 전체 `candidate`로 제출한다. QA의 기능 확인과 SRE의 지표·관찰 결과를 `health`에 남긴다. 통과한 뒤 다음 환경의 승인을 확인한다. |
| `cancel` | 적용 시작 전 중단한 이유를 남긴다. |
| `fail` | 적용 중 실패하거나 검증 후 문제가 발견되면 다음 환경 진행을 멈추고 실패 근거를 기록한다. |
| `approve_rollback` → `rollback` | 별도 복구 승인 근거를 남긴다. 실제 복구가 시작되면 해당 환경의 `previous`와 일치하는 `target`을 제출한다. |
| `restored` 또는 `rollback_failed` | 복구 확인 시 `target`과 실제 `health`를 남긴다. 실패하면 원인과 영향을 기록하고 재시도 전에 다시 복구 승인을 확인한다. |

`candidate`에는 [릴리즈 후보](../jarvis-release/SKILL.md#조율자-인계)의 제품 버전·후보 번호·전체 구성 요소를 넣는다. 대상이 다르거나 확인 근거가 부족하면 성공으로 기록하지 않는다. `stale`이면 다음 환경으로 진행하지 않고 실패·복구 사실은 기존 이력에 남긴다. 새 배포 시도는 새 릴리즈 작업 ID로 검증한다.
