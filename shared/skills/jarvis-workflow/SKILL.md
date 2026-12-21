---
name: jarvis-workflow
description: Jarvis 통합 진입점. 기획과 디자인 시스템, 이슈 처리, 개발·개선, UI/UX, Kubernetes, 운영 진단, README, 릴리즈와 배포를 조율한다. DevOps Engineer에게 브랜치·GitHub PR 정책, Jenkins, Jira 버전, 릴리즈 노트 자동 생성, 배포·롤백 절차, Codex 규칙을 맡긴다.
---

# 플로우 선택과 실행

이 스킬을 호출한 메인 에이전트가 조율자다. 사용자 요청에서 목표, 종료 지점, 작업 위치와 제약을 확인한다. 선택만 요청받으면 아래 표로 선택한 이유만 답한다. 실행할 때는 선택한 플로우의 설치 여부와 필요한 의존성을 확인하고 해당 플로우의 `SKILL.md`를 단계별 지침으로 읽는다. 미설치라면 필요한 설치 옵션과 현재 단계를 알린다.

## 프로젝트 티켓 설정

조율자가 프로젝트 루트의 `.jarvis/config.json`을 읽는다. 설명이나 아이디어 요청, 읽기 전용 운영 진단, 격리 테스트에서는 외부 티켓을 변경하지 않는다. 설정 누락, 잘못된 값, 대상 불일치 시 로컬 초안만 남기고 이유를 알린다. 외부 쓰기는 사용자가 허용한 범위에서만 진행한다.

- `tracker: local`은 로컬 초안과 작업 ID를 사용한다.
- `tracker: github`는 `repository`에 지정한 소유자/저장소에서 GitHub Issues 도구로 기존 이슈를 찾는다. 필요할 때 생성하고 같은 이슈에 검증 결과와 남은 작업을 기록한다. 번호와 링크를 보고한다.
- `tracker: jira`는 `site_url`, `project_key`가 일치하는 Jira 프로젝트에서 [공통 티켓 절차](references/jira.md)를 따른다.

### Jira 작업 착수와 검증 기록

모든 변경 플로우에서 조율자가 **착수 전에** [유즈케이스별 에픽·스토리, 직군별 Task, 단계별 Subtask](references/jira.md)를 검색하고 필요한 항목만 생성한다. 같은 에픽의 스토리와 Task는 `Relates`로 연결한다. 작업별 키와 상태를 다시 조회한 뒤 담당자에게 넘긴다. 인계·재배정·커밋·푸시에는 해당 Task를 유지하고 검증 결과와 티켓 링크를 보고한다.

## 요청별 배정

저장소 이름이나 단일 키워드보다 기대하는 동작, 관찰된 증상, 변경 대상을 우선한다. 스킬 경로는 이 파일의 상위 skills 디렉터리 아래 `<스킬 이름>/SKILL.md`다.

| 요청의 목표 | 실행할 스킬 | 설치 옵션 |
|---|---|---|
| FE·BE 공통 브랜치 전략, GitHub 보호·PR 정책, Jenkins 파이프라인, Jira 버전 연결, 릴리즈 노트 자동 생성, 배포·복구 절차 설계, Codex 공통 작업 규칙 | [`jarvis-devops`](../jarvis-devops/SKILL.md) | 모든 플로우에 포함 |
| 제품 버전 결정, 릴리즈 후보 구성, 변경 내역과 배포 준비 상태 확인 | [`jarvis-release`](../jarvis-release/SKILL.md) | 모든 플로우에 포함 |
| 릴리즈 후보의 환경별 배포 계획, 승인·적용 이력, 배포 후 검증과 롤백 관리 | [`jarvis-deployment`](../jarvis-deployment/SKILL.md) | 모든 플로우에 포함 |
| 프로젝트에 계속 사용할 화면·기능 기획서와 디자인 시스템의 구축·정리·갱신·점검 | `jarvis-standards-workflow` | `--flow standards` |
| 기존 동작을 유지하는 리팩터링, 성능 개선, 기술 부채 해소, 보안 강화 | `jarvis-maintenance-workflow` | `--flow maintenance` |
| 화면 흐름·시안·디자인 명세의 설계 또는 검토까지만 요청 | `jarvis-design-workflow` | `--flow design` |
| 프로젝트나 패키지 README의 신규 작성·갱신·정합성 검토 | `jarvis-docs-workflow` | `--flow docs` |
| 운영 서비스의 장애·지연·오류·DB 포화 징후를 관측 자료로 진단하고 완화안 검토 | `jarvis-sre-workflow` | `--flow sre` |
| 이미 기대하던 동작의 실패를 관찰·티켓화·재현·수정·재검증 | `jarvis-issue-workflow` | `--flow issue` |
| 새 사용자 동작이나 의도적인 동작 변경을 명세·설계·구현 | `jarvis-feature-workflow` | `--flow feature` |
| Kubernetes/GitOps 선언, Helm 차트, 환경별 values 또는 정책을 검토·변경·로컬 검증 | `jarvis-infra-workflow` | `--flow infra` |

현재 장애의 영향과 원인 파악은 운영 진단, 기대 동작의 복구는 이슈, 같은 결과를 더 빠르게 내는 로컬 코드 변경은 유지보수다. 새 화면을 실제 구현하면 기능 플로우에 디자인 작업을 포함한다. 기존 컴포넌트의 내부 구조만 정리하면 유지보수다. 목적이 불분명하면 티켓·명세 등 맥락을 확인하고 선택에 따라 결과가 달라질 때만 한 가지를 질문한다.

이어서 작업하라는 요청은 [jarvis-memory](../jarvis-memory/SKILL.md)의 `list`와 `resume`으로 기존 목표와 플로우를 확인한다. 선택한 이유를 한 줄로 알린다. 실행할 때 [jarvis-context](../jarvis-context/SKILL.md)로 관련 규칙과 과거 결함을 찾고 [위임과 재검증 절차](references/dispatch.md)에 따라 실제 하위 에이전트를 호출한다. 조율자는 단계마다 인계를 저장한다. 아래 순서 중 요청 범위와 남은 일에 맞는 단계만 배정한다.

| 플로우 | 역할별 순서 |
|---|---|
| 개발·운영 공통 절차 | [DevOps Engineer](references/devops.md)가 요청한 정책과 자동화만 작업별로 분리하고 실제 설정을 대조한다. 변경은 독립 리뷰 후 QA로 넘긴다. |
| 릴리즈 준비 | [릴리즈 매니저](references/release-manager.md)가 버전과 후보를 확정한다. 독립 QA가 같은 후보를 판정한 뒤 릴리즈 매니저가 결과와 남은 위험을 정리한다. |
| 배포 관리 | [DevOps](references/devops.md)가 릴리즈 작업 ID로 [배포 기록](references/dispatch.md#배포-관리)을 확인한다. 환경마다 승인과 적용 버전을 대조하고 QA와 SRE가 기능 및 서비스 상태를 확인한다. |
| 프로젝트 기준 | 기획자가 화면과 기능의 의도를, 디자이너가 토큰과 공용 컴포넌트 규칙을 관리한다. 근거와 적용 범위를 연결하고 독립 검증한다. |
| 유지보수 | 담당 직군이 변경 전 동작과 목표를 기록한다. 복수 모듈은 Tech Lead, 성능 개선은 성능 담당자가 참여한다. 개발 후 독립 리뷰와 전후 비교 QA를 수행한다. |
| 디자인 | 디자이너가 흐름과 상태별 시안을 만들고 독립 리뷰와 QA가 디자인 시스템, 접근성과 인계 조건을 검증한다. |
| 기능 개발 | [기획](references/planner.md)이 인수 조건을 정한다. [설계](references/architect.md)가 계약과 작업을 나누는 동안 [QA](references/qa.md)가 검증 시나리오를 준비한다. 직군별 담당자가 [구현·수렴](references/developer.md)을 마치면 리뷰와 QA를 진행한다. |
| 이슈 처리 | QA가 관찰·재현한다. 조율자가 티켓과 분류를 관리한다. 기대 동작이 모호하면 기획, 계약 변경이 필요하면 설계를 부른다. 개발이 수정하고 QA가 같은 조건으로 검증한다. |
| 인프라 | 설계가 환경별 입력과 리소스 관계를 찾고 DevOps가 선언을 검토한다. 변경 요청일 때만 수정한다. QA가 해당 입력으로 로컬 검증한다. |
| 운영 진단 | SRE가 영향과 시점을 확인한다. 확인된 근거에 따라 DBA 등 필요한 직군과 원인을 분석하고 QA가 관측 자료와 결론을 대조한다. 운영 변경은 수행하지 않는다. |
| 문서화 | [문서화 담당자](references/documentation.md)가 실제 구현과 README를 대조하고 요청한 범위만 작성·갱신한다. 리뷰어와 QA가 변경 및 사용 절차를 확인한다. |

화면·기능을 기획·설계·수정하기 전 [프로젝트 기준](references/standards.md)을 찾아 작업별로 연결한다. 기존 기준과 어긋나면 변경 근거를 먼저 확인한다. 혼합 요청은 [업무별 인계](references/activities.md)에 따라 작업 ID를 나눈다. 원래 플로우에서 [디자인](references/dispatch.md#디자인-작업)과 [문서 작업](references/dispatch.md#문서-작업)을 함께 배정할 수 있다. README의 사용법만 고치는 일에는 제품 구현·배포 절차를 시작하지 않는다.

명세·계획·재현까지만 요청받으면 해당 산출물을 반환하고 종료한다. 검증만 요청받으면 수정 권한을 주지 않는다. 모든 수정본은 [jarvis-review](../jarvis-review/SKILL.md)를 맡은 독립 리뷰어의 검토를 통과한 뒤 별도 QA가 검증한다. 실패는 조율자가 저장된 판정에 따라 담당자에게 다시 보낸다. 최종 결과에는 작업 ID, 실제 참여한 역할, 재배정 내역, 검증한 버전과 증거, 미해결 항목을 포함한다.
