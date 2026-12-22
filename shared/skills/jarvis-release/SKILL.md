---
name: jarvis-release
description: 릴리즈 매니저가 제품 버전과 릴리스 후보의 커밋·아티팩트를 확정하고 변경 내역, QA 근거, 배포 순서와 롤백 계획을 정리한다.
---

# 릴리즈 후보 준비

단독 호출 시 [통합 진입점](../jarvis-workflow/SKILL.md)의 역할 배정과 작업 인계를 따른다. [릴리즈 매니저](../jarvis-workflow/references/release-manager.md)는 요청한 범위의 제안과 검증 자료를 작성한다. 이 작업은 읽기 전용이다.

## 버전과 범위 결정

1. 기존 태그·릴리즈 기록, 버전 파일과 배포 자동화에서 버전 정책과 직전 배포 버전을 확인한다. 제품 버전과 저장소별 버전을 구분한다. 정책이 없다면 호환성을 근거로 후보 버전과 이유를 제안한다. 예를 들어 SemVer에서는 호환을 깨는 변경은 major, 호환되는 기능 추가는 minor, 결함 수정은 patch를 올린다. 이미 게시된 버전의 재사용이나 태그 이동은 금지한다.
2. 직전 배포부터 대상 커밋까지의 차이를 이슈·PR·변경 기록과 맞춘다. 포함·제외한 티켓, 사용자에게 달라지는 동작, 알려진 문제와 업그레이드 절차로 릴리즈 노트 초안을 작성한다. 버전 제안이나 초안만 요청하면 여기서 마친다.
3. 각 저장소의 전체 커밋 SHA와 CI 빌드가 만든 아티팩트의 SHA-256을 교차 확인한다. 소스 자체를 사용하는 GitOps 선언 등은 같은 커밋에 `git:`을 붙여 표시한다. 이동 가능한 브랜치·태그나 짧은 SHA로 후보를 확정하지 않는다. 이미지가 있다면 실제 다이제스트를 확인한다.
4. API·DB·클라이언트 호환성, 마이그레이션 순서와 되돌릴 수 없는 변경을 검토한다. 환경별 적용 순서, 단계별 상태 확인, 중단 기준, 복구할 직전 버전과 복구 확인 방법을 기록한다. 복구가 불가능하면 대안과 남은 위험을 명시하고 검증 전까지 보류한다.

## 조율자 인계

다른 작업과 함께 요청받아도 제품 변경 검증이 끝난 뒤 별도 작업 ID로 진행한다. [작업 저장](../jarvis-memory/SKILL.md#단계-인계)에 `flow: release`, `mode: verify`, `work: {"R":"release"}`, `next: consult`를 사용한다. `paths`는 조율 기준 저장소의 버전 파일과 실제 검증 자료를 포함한다. 다른 저장소는 아래 `candidate.components`에 각각 등록한다. 첫 인계에서 후보가 미정이면 생략할 수 있다.

확정 후 릴리즈 매니저의 실제 ID를 `assignees`에, 검토에 참여한 담당자를 `analysts`에 기록한다. `next: qa`로 인계할 때 첫 인계의 목표와 경로를 유지하고 아래 예시의 값을 실제 근거로 교체한다. 제품의 인수 조건과 회귀 항목은 `required`에 추가한다.

```json
{
  "flow": "release", "mode": "verify", "next": "qa",
  "goal": "2.1.0 배포 준비 상태 확인", "paths": ["CHANGELOG.md"],
  "work": {"R": "release"}, "assignees": {"R": "manager-1"},
  "required": {"R/login": "R"}, "handoff": "로그인 호환성과 직전 버전 복구 확인",
  "candidate": {
    "product_version": "2.1.0", "rc": "2.1.0-rc.1",
    "components": {
      "web": {"commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "artifact": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
      "gitops": {"commit": "cccccccccccccccccccccccccccccccccccccccc", "artifact": "git:cccccccccccccccccccccccccccccccccccccccc"}
    }
  }
}
```

## 독립 QA 판정

[QA](../jarvis-workflow/references/qa.md)가 [공통 검증](../jarvis-verify/SKILL.md)으로 후보와 증거를 직접 대조한다. [보고서](../jarvis-workflow/references/dispatch.md#qa-인계)의 `version`은 저장 시 계산한 작업 해시다. 제품 버전과 후보 번호는 `candidate`에 별도로 유지한다.

| 자동 조건 | QA가 확인할 내용 |
|---|---|
| `R/candidate` | 빌드 및 저장소에서 확인한 전체 `candidate` 객체를 해당 검사 항목의 `candidate` 필드에 넣는다. 통과 시 `expected`, `actual`이 모두 정확한 `rc`이며 각 컴포넌트가 일치해야 한다. |
| `R/scope` | 버전 정책, 비교 기준, 포함 티켓과 릴리즈 노트가 일치한다. |
| `R/compatibility` | 혼합 버전의 호환성과 데이터 이행 순서를 검증했다. |
| `R/acceptance` | 해당 후보에서 실제 인수 조건과 회귀 검사가 통과했다. |
| `R/rollout`, `R/rollback` | 적용 순서·중단 기준과 복구 대상·확인 절차를 각각 검증했다. |

실패는 `fail`, 실행하지 못한 검사는 `not_run`과 근거로 보고한다. 조율자는 `resume`의 `stale`이 거짓이고 QA가 `passed`로 끝난 동일 후보에 한해 준비 완료로 보고한다. 다른 저장소와 아티팩트는 자동 추적되지 않으므로 최종 판단 직전 실제 대상과 다시 비교한다. 후보가 바뀌면 새 후보 번호와 작업 ID를 사용해 전체 검증을 반복한다. 검증 완료만으로 태그·게시·배포·롤백·공지를 실행하지 않는다.

환경별 배포 관리까지 요청받으면 릴리즈 작업 ID와 `version`, 전체 `candidate`, QA 결과 및 복구 계획을 [DevOps의 배포 절차](../jarvis-deployment/SKILL.md)에 인계한다. 각 환경의 승인과 적용 결과는 같은 ID로 별도 기록한다.

## 정책을 사용하는 워크스페이스

[브랜치와 릴리즈 실행 절차](../jarvis-workflow/references/release-flow.md)에 따라 사전 검사와 선택한 환경의 인수 QA를 구분한다. 등록된 후보의 SHA와 이미지 다이제스트가 변경되면 새 RC로 다시 검증한다.
