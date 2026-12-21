---
name: jarvis-devops
description: DevOps Engineer가 저장소 운영 정책과 전달 자동화를 설계하고 검증한다. 현황 조사, 정책 초안, 로컬 변경과 실제 적용을 구분한다.
---

# 개발과 운영을 연결하는 작업

[조율자](../jarvis-workflow/SKILL.md)가 요청의 산출물에 따라 아래에서 필요한 행만 고른다. 한 요청에 여러 목적이 있으면 각각 다른 작업 ID를 준다. [DevOps Engineer](../jarvis-workflow/references/devops.md)의 내부 ID는 `devops`다. 다른 플로우에서 부른 경우에도 이 표를 재사용한다.

| 요청한 산출물 | `work` 영역과 실행 스킬 | 독립 QA 조건의 접미사 |
|---|---|---|
| FE·BE 공통 분기와 통합 전략 | [branch-strategy](../jarvis-branch-strategy/SKILL.md) | `bases`, `integration` |
| GitHub 보호 규칙과 PR 병합 조건 | [pr-policy](../jarvis-pr-policy/SKILL.md) | `protection`, `merge` |
| Jenkins 환경별 파이프라인 | [jenkins](../jarvis-jenkins/SKILL.md) | `environments`, `promotion` |
| Jira 버전과 티켓 연결 | [jira-version](../jarvis-jira-version/SKILL.md) | `identity`, `issues` |
| Git 변경 내역에서 노트 자동 생성 | [release-notes](../jarvis-release-notes/SKILL.md) | `range`, `traceability` |
| 운영 배포·롤백 절차 설계 및 검토 | [deployment-procedure](../jarvis-deployment-procedure/SKILL.md) | `rollout`, `rollback` |
| Codex 공통 작업 규칙 | [codex-rules](../jarvis-codex-rules/SKILL.md) | `scope`, `commands` |

## 인계하기

1. [맥락 수집](../jarvis-context/SKILL.md)의 `devops`, `conventions`와 실제 저장소의 규칙을 확인한다. 현재 설정, 제안, 적용 증거를 따로 적는다. 조회 권한이 없으면 해당 항목을 미확인으로 표시한다. 사용자 요청과 무관한 정책을 정하지 않는다.
2. 변경 요청은 조율자가 [티켓](../jarvis-workflow/references/jira.md)을 먼저 연결한다. [작업 저장](../jarvis-memory/SKILL.md)에 아래처럼 `flow: devops`와 영역을 넣는다. 예시는 PR과 Jenkins만 확인한다. 실제 조사한 파일로 바꾸고 저장소가 여러 개면 기준 저장소의 `paths`에 다른 저장소별 SHA와 확인한 설정을 담은 비밀값 없는 증거 파일도 넣는다.
3. `consult`에서 해당 역할의 자문을 모은다. `assignees`에는 구현·분석 담당자의 실제 ID, `analysts`에는 자문자 ID를 넣는다. `skills`의 해당 단계만 실행한다. 검토는 `verify`에서 바로 `qa`로, 파일 변경은 `change`에서 `developer`와 독립 `review`를 거쳐 `qa`로 넘긴다. 검토만 요청하면 저장소 파일이나 외부 시스템을 변경하지 않는다.
4. [공통 검증](../jarvis-verify/SKILL.md)에서 `P/merge`처럼 자동 생성된 모든 조건에 기대값·관찰값·근거를 보고한다. 설정 자체를 검증할 수 없으면 `not_run`이다. 로컬 제안을 검증한 경우 실제 적용 여부를 별도로 표시한다. 구현 결함은 해당 작업의 DevOps 담당자에게 돌리고 변경 후 전체 조건을 재검증한다.

```json
{"flow":"devops","mode":"verify","next":"consult",
 "goal":"웹 PR 정책과 Jenkins 환경 분기 점검",
 "work":{"P":"pr-policy","J":"jenkins"},
 "paths":[".github/CODEOWNERS","Jenkinsfile"],
 "handoff":"현재 승인 조건과 환경별 배포 경로를 확인한다."}
```

같은 요청에서 README도 바꾸면 [문서 작업](../jarvis-workflow/references/dispatch.md#문서-작업)을 별도 ID로 추가한다. 예를 들어 `work`에 `{"J":"jenkins","D":"readme"}`를 지정하고 `required`에 `{"D/usage":"D"}`를 추가한다. DevOps 변경 후 `document`에서 문서화 담당자에게 인계하고 통합본을 리뷰한다. README만 요청하면 문서화 플로우를 쓴다.

## 실제 변경으로 이어질 때

정책 검토나 노트 생성에는 게시·머지·배포 권한이 없다. 외부 변경을 요청받으면 조율자가 대상과 기존 값, 변경 차이, 필요한 권한과 복원 방법을 확인한다. 적용 직전에 다시 조회하고 변경 후 실측값을 남긴다. 응답이 끊기면 중복 실행 전에 결과를 조회한다. 독립 QA 통과만으로 외부 작업을 시작하지 않는다.

버전 확정과 후보 선정은 [릴리즈](../jarvis-release/SKILL.md), 실제 배포·롤백은 해당 릴리즈 ID의 [배포 이력](../jarvis-deployment/SKILL.md)으로 인계한다. DevOps 정책 작업 ID를 배포용 릴리즈 ID로 쓸 수 없다.
