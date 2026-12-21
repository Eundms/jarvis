# 위임과 재검증

## 조율자

[적응형 계획](adaptive.md)의 등급과 근거를 확인한다. Jira 변경 작업은 조율자가 [티켓 관계와 상태](jira.md)를 확인한 뒤 인계한다. 각 담당자에게 작업 ID와 해당 Task·Subtask 키를 함께 전달한다. `adaptive.groups`에서 같은 직군의 관련 작업은 한 번에 배정하고 `memory.py brief 작업ID 담당작업ID`로 관련 근거만 전달한다. 독립 리뷰와 QA는 전체 작업과 모든 필수 조건을 확인한다.

1. [작업 기록](../../jarvis-memory/SKILL.md)과 [프로젝트 맥락](../../jarvis-context/SKILL.md)을 확인한다. 현재 호스트의 하위 에이전트 도구(예: Codex `spawn_agent`, Claude Code `Agent`)로 각 역할을 별도 실행한다. 위임할 수 없으면 가능한 단계는 단일 실행으로 진행하고 독립 검토가 필요한 단계는 `blocked`로 남긴다. 별칭으로 독립 검증을 대신하지 않는다.
2. 작업마다 ID를 붙이고 역할별 실제 에이전트 ID와 산출물 위치를 기록한다. **작업 ID, 역할 지침의 절대 경로, 원래 요청과 제약, 프로젝트 루트, 플로우 파일과 담당 단계, 인수 조건 ID, 입력 산출물, 수정 가능한 경로, 종료 지점**을 전달한다. 하위 에이전트는 맡은 단계만 수행하고 결과·변경 경로·근거·남은 문제를 조율자에게 반환한다. 하위 위임, Jira 쓰기, 커밋·푸시·배포는 조율자에게 맡긴다. 외부 작업에는 원래 요청의 권한 범위를 적용한다.
3. 명세를 공유한 뒤 QA의 시나리오 준비와 설계처럼 독립된 작업은 병렬로 진행한다. 같은 파일을 수정하거나 브랜치를 전환하는 작업은 순서대로 실행한다. 동시 실행 한도에 도달하면 진행 중인 작업의 결과를 회수하고 빈 자리에서 위임을 재시도한다.
4. 최초 배정과 각 단계의 인계에 `memory.py save`를 사용한다. 완료된 릴리즈의 [배포 관리](#배포-관리)는 `deployment.py`로 이어간다. 수정 경로가 정해지면 관련 실패 이력과 회귀 조건을 개발·리뷰·QA에 전달한다. 구현 결과가 모이면 [독립 리뷰](../../jarvis-review/SKILL.md)를 별도 에이전트에 배정한다. 리뷰가 통과한 통합 버전만 QA가 검증한다. 검증 전용 요청과 수정 전 재현은 코드 리뷰를 생략한다.

## 직군 배정

조율자가 사용자 목표, 코드 경로와 관측 근거로 작업 영역을 정한다. 최초 범위 확정 시 `memory.py save` 입력에 `work`(작업 ID → 영역), `signals`(추가 자문 근거)를 넣는다. [직군 배정 코드](../scripts/team.py)가 반환한 `team.lead`는 첫 단계 담당이며 전체 조율은 메인 에이전트가 유지한다. `owners`의 담당자와 `team.advisors`의 자문 담당을 요청한 단계에서만 실제 호출한다. 같은 역할의 관련 작업을 묶고, 이미 참여한 역할에는 추가 질문만 전달한다. 파일이 존재한다는 이유만으로 관련 직군을 전부 부르지 않는다.

| 작업 영역 | 담당과 지침 | 추가 자문이 필요한 근거 |
|---|---|---|
| `product-plan` 화면·기능 기준, `design-system` 디자인 시스템 | [기획](planner.md), [디자이너](designer.md) | [기준 목록과 영향 범위](standards.md) |
| `ui` 화면 구현, `web` 브라우저 로직 | [frontend](frontend.md), ui에는 디자이너 동참 | `browser` 클라이언트 증상 |
| `design` UX 흐름·화면 시안·디자인 명세 | [designer](designer.md) | `user-flow` 화면 흐름 |
| 모듈 간 책임 조정·기술 부채 | [tech-lead](tech-lead.md) | `cross-module` 여러 모듈의 책임 변경 |
| `api`, `service`, `query` 앱 쿼리 | [backend](backend.md), query에는 [dba](dba.md) 동참 | `application` 앱 예외·트랜잭션 |
| `schema`, `migration`, `db-health` 상태 진단 | [dba](dba.md) | `database` SQL·락·연결 대기·용량 |
| `gitops` 배포 선언, `cloud` 공급자 리소스 | [devops](devops.md), [cloud](cloud.md) | `deployment` 배포·Pod 변화, `provider` 공급자 한도·네트워크 |
| [브랜치부터 운영 절차까지 7개 업무](../../jarvis-devops/SKILL.md) | [DevOps Engineer](devops.md) · `flow: devops` | PR 보호는 보안, Jira 버전과 노트는 릴리즈 매니저, 운영 절차는 SRE |
| `health` 운영 지표 | [sre](sre.md) | `reliability` 가용성·복구 기준 |
| `readme` 프로젝트·패키지 README | [documentation](documentation.md) | `usage` 설치·설정·호출 방법의 변화 |
| `release` 제품 버전·릴리즈 후보·배포 준비 | [release-manager](release-manager.md) | `deployment` 적용 순서, `database` 이행 계획, `contract` 호환성 |
| 영역 공통 | [기획](planner.md), [설계](architect.md) | `requirements` 요구 충돌, `contract` 계약 변경 |
| 영역 공통 | [security](security.md), [performance](performance.md), [cost](cost.md) | `access` 인증·권한·민감 정보, `bottleneck` 성능 비교, `spend` 과금 |

예를 들어 `"work":{"W1":"ui","W2":"query","W3":"migration"},"signals":["access"]`이면 프론트·백엔드·DBA가 각각 맡고 UX·보안이 자문한다. W2 쿼리도 W3의 DBA가 함께 검토한다. 자문은 `next: consult`로 저장하고 근거·위험·검증 조건만 받는다. 새 근거가 생기면 기존 작업을 유지하고 영역을 추가한다. `developer`는 구현 단계명이다. 이 단계의 각 담당자에게 [공통 개발 지침](developer.md)과 담당 직군 지침을 함께 준다. 변경은 해당 작업의 지정 로컬 경로에 한정한다. 자문, 운영 진단, 검증 전용에서는 모든 직군이 제품과 운영 환경을 변경할 수 없다.

직군별로 [업무 유형과 검증 조건](activities.md)을 확인한다. `activities`와 `work`는 같은 ID를 사용한다. 조율자는 유형별 공통 스킬과 원래 플로우의 지침을 함께 전달한다. 화면·기능 작업은 [적용할 기준](standards.md#구현과-검증)을 연결하고 담당자·리뷰어·QA에 같은 문서 경로, 버전과 조건 ID를 넘긴다.

## 디자인 작업

기획의 요구와 인수 조건이 정해지면 새 흐름이나 시안이 필요한 경우 `work: {"D1":"design","F1":"ui"}`처럼 디자인과 구현을 나눈다. `next: design`으로 디자이너가 [공통 디자인 스킬](../../jarvis-ui-design/SKILL.md)을 사용해 상태별 명세를 작성한다. Architect는 기술 계약을 맡는다. 공용 컴포넌트·색상 토큰·상태별 입력과 명세 경로를 프론트와 QA에게 준다. 디자인과 구현의 담당자 ID, 근거 파일, 검증 조건을 각각 저장한다. 기존 시안을 그대로 구현하면 `ui` 담당자가 디자이너 자문만 받는다.

## 문서 작업

1. README 작성·갱신이 명시되면 `work`에 별도 작업 ID와 `readme`를 넣는다. 기능·이슈·인프라 변경으로 설치법, 환경 변수, 공개 API·명령, 테스트 또는 사용 절차가 달라지면 `signals`에 `usage`를 추가해 문서화 담당자가 영향부터 확인하게 한다. 단순 내부 리팩터링이나 문서가 이미 정확한 경우에는 불필요하게 편집하지 않는다.
2. 허용된 변경 범위에서 기존 설명이 낡았거나 새 안내가 필요하면 제품 담당자의 결과를 받은 뒤 `next: document`로 저장한다. [문서화 담당자](documentation.md)에게 [공통 README 스킬](../../jarvis-readme/SKILL.md), 변경 근거와 문서 경로만 배정한다. 혼합 작업에서는 기존 플로우를 유지하며 별도 문서 플로우 설치가 필요 없다. 검증 전용, 운영 진단 또는 문서 편집이 제외된 요청에서는 수정 없이 차이만 보고한다.
3. `paths`에 README와 근거 파일을 넣고, 문서별 필수 조건과 실제 담당 ID를 기록한다. 제품과 문서를 합친 최종 버전을 한 번에 리뷰·QA로 보낸다. 재작업으로 사용법이 달라지면 같은 문서 담당자에게 다시 확인시킨다.

## 릴리즈 관리

버전 선정, 릴리즈 노트 확정이나 배포 준비 판정은 별도 `flow: release`, `mode: verify`, `work: {"R":"release"}`로 [릴리즈 매니저](release-manager.md)를 호출한다. Jira 버전 동기화, Git 이력에서 노트 초안 생성이나 관련 자동화는 [DevOps Engineer](../../jarvis-devops/SKILL.md)에게 맡긴다. 두 목적이 모두 있으면 작업 ID를 분리하고 같은 커밋과 버전 근거를 넘긴다. [릴리즈 후보 인계](../../jarvis-release/SKILL.md#조율자-인계)에 따라 매니저와 독립 QA에게 같은 후보를 전달한다. QA가 실패하면 담당 작업에 근거를 전달하고 출시를 보류한다. 승인된 실행 범위는 별도로 확인한다.

## 배포 관리

환경별 승인·적용·복구 이력을 관리할 때는 [공통 배포 절차](../../jarvis-deployment/SKILL.md)를 따른다. 조율자는 같은 체크아웃에서 릴리즈 작업 ID로 `deployment.py`를 사용한다. `memory.py save`로 완료된 릴리즈를 갱신하지 않는다. 선언 변경은 인프라, 장애 원인 진단은 운영 진단으로 분리한다.

배포 계획의 `team.lead`인 [DevOps](devops.md)가 환경별 계획과 실제 기록을 대조한다. `team.advisors` 중 [릴리즈 매니저](release-manager.md)는 후보와 적용 순서, [QA](qa.md)는 핵심 기능, [SRE](sre.md)는 서비스 지표와 중단 조건을 확인한다. 조율자가 근거를 모아 단계별로 기록한다. 실제 배포나 롤백은 조율자가 해당 작업과 환경에 명시적으로 허용받은 범위에서만 실행한다.

## QA 인계

조율자는 [저장 명령](../../jarvis-memory/SKILL.md#단계-인계)의 응답에서 다음 필드를 포함한 작업 입력을 리뷰어와 QA에 차례로 전달한다. `required`는 회귀 항목을 포함한 필수 시나리오 ID를 담당 작업 ID에 연결한다. `version`은 HEAD와 작업 파일에서 계산한다. 검증만 요청받으면 `mode`는 `verify`다.

```json
{"mode":"change","attempt":1,"version":"build-42","required":{"A1":"FE-1","A2":"BE-1"},"owners":{"FE-1":"frontend","BE-1":"backend"},"assignees":{"FE-1":"fe-dev-1","BE-1":"be-dev-1"}}
```

리뷰어는 변경 근거를 검토하고 QA는 [공통 검증](../../jarvis-verify/SKILL.md)을 실행한다. 각각 실제 에이전트 ID와 독립적으로 확인한 버전, 조건별 기대값·관찰값·증거를 보고한다. `not_run`에는 미실행 이유를 적는다. 실패에는 원인 분류와 예방 요약 및 회귀 방법을 남긴다. 이력에 남는 `evidence`는 비밀값이나 원문 로그를 제외한 파일·줄, 관찰 요약이나 미실행 사유로 작성한다.

```json
{"agent":"qa-1","version":"build-42","checks":[
  {"id":"A1","status":"fail","cause":"implementation","expected":"목적지 창","actual":"첫 번째 창","evidence":"worker.tap 12행","lesson":"날짜가 있는 URL은 쿼리까지 비교한다.","regression":"다른 날짜 창을 먼저 나열해 목적지 창에만 요청하는지 확인한다."},
  {"id":"A2","status":"pass","expected":"새 창 1개","actual":"새 창 1개","evidence":"worker.tap 23행"}
]}
```

조율자가 `memory.py review` 또는 `memory.py qa`에 보고서를 제출한다. 이 명령이 `route_qa.py`로 판정하고 상태와 이력을 함께 저장한다. 버전이 다르면 현재 파일에서 다시 검증한다.

| 실패 원인 | 재배정과 후속 작업 |
|---|---|
| `requirement` | 기획이 요구 충돌을 해소하면 영향받는 설계와 구현을 갱신한다. 사용자 결정이 필요하면 해당 항목을 보류한다. |
| `design` | 디자인 작업의 시안 오류는 담당 디자이너, 기술 계약 오류는 Architect에게 돌려보낸다. 시안과 다른 구현은 프론트 작업 ID의 `implementation`이다. |
| `implementation` | `required`로 찾은 작업 ID의 `owners` 직군이 재현하고 수정한다. 직군 기록이 없는 이전 작업은 기존 `developer`로 돌아간다. |
| `test` | QA가 하네스나 테스트 입력을 교정한다. 원래 기대값 변경은 기획의 판단이 필요하다. |
| `unknown` 또는 `not_run` | 근거가 부족하거나 실행할 수 없는 항목은 차단 사유와 재개 조건을 남긴다. |

## 결과 처리

- `reassign`이면 반환된 각 `task`와 `role`의 기존 에이전트를 후속 호출한다. `agent`가 있으면 해당 ID를 우선 사용한다. 재사용할 수 없으면 같은 역할로 새로 위임하고 `assignees`를 갱신한다. 실패한 ID의 기대값·관찰값·증거와 기존 산출물을 함께 넘긴다. 원인이 여러 개면 기획 → 설계 → 개발 → QA 순으로 의존성을 조정하고, 독립적인 수정은 함께 진행한다.
- 수정 뒤에는 새 버전을 저장해 리뷰와 QA에 필수 시나리오 전체를 돌려보낸다. 새 근거나 변경 없이 같은 실패가 반복되면 중단한다. 재배정은 자동으로 집계하며 리뷰와 QA 합계 최대 두 번이다. 재배정과 함께 반환된 `blocked` 항목도 다음 회차에 유지한다.
- `passed`이면 응답의 `next`를 따른다. 리뷰 통과 시 `qa`, QA 통과 시 `done`이다. `report`는 검증 전용 요청의 미통과 결과, `blocked`는 추가 입력이나 환경이 필요한 상태다. 이 둘은 실패·미실행과 재개 조건을 보고하고 종료한다.
