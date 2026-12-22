---
name: jarvis-deployment
description: QA를 통과한 릴리즈의 환경별 배포를 관리한다. 적용 직전에 승인과 실제 후보를 다시 확인해 실행을 한 번만 허용하고 배포 후 상태와 롤백 이력을 확인한다.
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
| `approve` → `start` | 해당 환경의 승인을 먼저 기록한다. 실제 적용 직전에 아래 `begin` 명령이 실행 ID와 전체 `candidate`를 검사하고 `start`를 기록한다. |
| `verify` | 적용된 모든 컴포넌트의 커밋·아티팩트를 직접 확인해 전체 `candidate`로 제출한다. QA의 기능 확인과 SRE의 지표·관찰 결과를 `health`에 남긴다. 통과한 뒤 다음 환경의 승인을 확인한다. |
| `cancel` | 적용 시작 전 중단한 이유를 남긴다. |
| `fail` | 적용 중 실패하거나 검증 후 문제가 발견되면 다음 환경 진행을 멈추고 실패 근거를 기록한다. |
| `approve_rollback` → `rollback` | 별도 복구 승인 근거를 남긴다. 실제 복구가 시작되면 해당 환경의 `previous`와 일치하는 `target`을 제출한다. |
| `restored` 또는 `rollback_failed` | 복구 확인 시 `target`과 실제 `health`를 남긴다. 실패하면 원인과 영향을 기록하고 재시도 전에 다시 복구 승인을 확인한다. |

`candidate`에는 [릴리즈 후보](../jarvis-release/SKILL.md#조율자-인계)의 제품 버전·후보 번호·전체 구성 요소를 넣는다. 대상이 다르거나 확인 근거가 부족하면 성공으로 기록하지 않는다. `stale`이면 다음 환경으로 진행하지 않고 실패·복구 사실은 기존 이력에 남긴다. 새 배포 시도는 새 릴리즈 작업 ID로 검증한다.

## 적용 직전 실행 차단

빌드와 승격을 분리한다. 먼저 이미지를 빌드하고 레지스트리의 다이제스트와 소스 커밋을 확인한다. GitOps를 사용하면 **동기화 대상에 푸시하기 전에** 검증할 선언 커밋을 준비한다. 이 조합으로 릴리즈 QA를 마치고 대상 환경 승인을 기록한다. 승인 후 다시 빌드하거나 커밋을 바꾸면 새 후보로 검증한다.

승격 작업에서 현재 적용하려는 실제 후보를 다시 읽어 `observed.json`을 만든다. 아래는 단일 웹 이미지 예시다. 여러 구성 요소가 있으면 변경하지 않은 API와 GitOps까지 QA의 전체 범위를 대조한다. `version`은 작업 해시이고 `evidence`는 이번 CI 실행 ID다. 저장한 후보를 그대로 복사해 실측을 대신하지 않는다.

```json
{
  "version": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "environment": "staging", "actor": "promotion-job", "evidence": "Jenkins promotion #113",
  "candidate": {
    "product_version": "2.1.0", "rc": "2.1.0-rc.1",
    "components": {
      "web": {"commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "artifact": "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}
    }
  }
}
```

Jenkins 승격 단계 예시다. `REL-21`과 `2`를 실제 승인된 작업과 응답의 `rev`로 교체한다. 보호된 단계에서 이번 실행 전용 `observed.json` 경로를 `OBSERVED_JSON`에 지정한다. 동시에 실행하는 작업끼리 입력과 결과 파일을 공유하지 않는다.

`./ci/apply-candidate`는 프로젝트가 제공해야 하는 고정 실행 파일이다. 성공 응답의 마지막 `history` 항목에서 `action=start`, `state=deploying`, 실행 ID와 환경을 확인하고 그 항목의 고정 커밋·다이제스트만 적용하도록 연결한다. 이동하는 태그나 브랜치를 다시 해석하지 않는다.

```groovy
stage('Promote approved candidate') {
    steps {
        sh '''
            set -eu
            umask 077
            D=.agents/skills/jarvis-workflow/scripts/deployment.py
            result=$(mktemp)
            trap 'rm -f "$result"' EXIT
            python3 -B "$D" begin REL-21 --rev 2 "$OBSERVED_JSON" > "$result" &&
                ./ci/apply-candidate "$result"
        '''
    }
}
```

- `begin`은 조회가 아니다. 하나의 SQLite 쓰기 트랜잭션에서 해당 작업의 릴리즈 QA 근거, 검증 입력, 후보 전체, 앞선 환경의 확인, 대상 환경의 승인 이력과 `rev`를 대조한다. 성공하면 `approved`에서 `deploying`으로 바꾸고 종료 코드 0을 반환한다. 동시에 같은 요청을 해도 한 건만 성공한다. 기존 `record`의 `action: start`도 같은 검사를 거치므로 두 명령을 연달아 실행하지 않는다.
- 실패하면 적용을 중단한다. 응답 유실, 실행 중단, 적용 실패 시 `status`와 CI 실행 ID, 실제 환경을 대조한다. 이미 `deploying`이면 다시 적용하지 않는다. 확인한 결과에 따라 `verify` 또는 `fail`을 기록한다. 롤백은 별도 승인과 복구 기준을 따른다.
- **신뢰 경계**는 신뢰할 수 있는 동일 체크아웃과 해당 Git 디렉터리의 Jarvis DB다. 작업 ID와 승인 정보, 실제 적용 대상은 보호된 CI 단계에서 관리한다. PR 코드나 임의 파라미터가 검사 도구·DB·입력·결과 파일을 바꾸거나 직접 승격할 수 없도록 권한을 분리한다. 새 워크스페이스에서 승인 이력을 임의로 재작성하지 않는다. Jarvis는 외부 승인자의 신원, 레지스트리나 클러스터 상태를 직접 확인하지 않으며 이 단계를 연결한 실행 경로에서만 차단할 수 있다.

## 정책을 사용하는 워크스페이스

[브랜치와 릴리즈 실행 절차](../jarvis-workflow/references/release-flow.md)에 따라 사전 검사와 Staging 인수 QA를 구분한다. 등록된 후보의 SHA와 이미지 다이제스트가 변경되면 새 RC로 다시 검증한다.
