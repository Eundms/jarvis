# 작업 기록과 역할별 절차

[Jarvis README](../README.md)

## 프로젝트의 기획 의도와 디자인 시스템 유지하기

기획자와 디자이너가 결정을 프로젝트 파일에 기록한다. 프로젝트 기준을 작성하거나 정리할 때는 전체 설치 또는 `--flow standards`를 사용한다. 이미 등록된 기준은 다른 플로우의 부분 설치에서도 읽을 수 있다.

| 담당 | 관리하는 내용 | 기존 문서가 없을 때의 기본 위치 |
|---|---|---|
| [기획자](../shared/skills/jarvis-product-spec/SKILL.md) | 화면 목적, 진입·복귀, 상태별 행동과 연결 기능 | `docs/product/screens/` |
| 기획자 | 기능별 입력, 권한, 처리 규칙, 예외와 인수 조건 ID | `docs/product/features/` |
| [디자이너](../shared/skills/jarvis-design-system/SKILL.md) | 토큰 용도, 공용 컴포넌트의 실제 속성과 상태, 접근성·반응형 규칙, 예외 | `docs/design-system/` |

원본 명세가 있으면 Spec Kit의 `spec.md` 등 기존 문서를 그대로 연결한다. [기준 목록 작성 예시](../shared/skills/jarvis-workflow/references/standards.md)에 따라 `docs/jarvis/standards.json`에 문서 ID, 상태, 확정 근거, 적용 경로와 참조 관계를 기록한다. 설치만으로 프로젝트의 기준 파일이 생성되지는 않는다.

예를 들어 검색 화면 `SCR-SEARCH`가 검색 정책 `FEAT-SEARCH`와 공용 버튼 규칙 `DS-BUTTON`을 참조한다고 하자. `src/search`가 해당 화면의 적용 경로라면 다음 작업에 세 기준이 함께 연결된다.

```text
$jarvis-workflow 검색 결과가 없을 때의 화면을 개선해줘. 기존 검색 정책과 디자인 시스템을 지켜줘.
$jarvis-workflow 공용 버튼 규칙을 바꾸면 어느 화면이 영향을 받는지 확인만 해줘.
```

1. 조율자는 경로와 참조 관계를 따라 원문을 찾는다. 작업이 여러 개면 `bindings`로 담당 작업을 지정한다. `context.py`의 `used_by`에서 공용 규칙을 사용하는 화면과 기능도 확인할 수 있다.
2. 개발자·리뷰어·QA는 같은 문서 버전을 대조한다. 예를 들어 검색 성공 0건의 ‘검색어 수정’과 조회 실패의 ‘다시 시도’를 각각 확인한다. 자동 추가된 기준별 검사에 ID와 검증 근거가 빠지거나 검토 중 문서가 바뀌면 완료로 처리할 수 없다.
3. 새 제안은 `draft`, 이미 결정된 기준은 `approved`, 폐기된 항목은 `retired`로 구분한다. 초안은 검증을 통과해도 자동 확정되지 않는다. 의도적인 변경은 사유와 영향 범위를 기준 문서에 먼저 반영하고 새 작업에서 구현을 검증한다.

## 작업 시작과 재개

새 작업은 [규모·위험별 인계](../shared/skills/jarvis-workflow/references/adaptive.md)를 먼저 확인한다. `plan`은 배정 미리보기, `save`는 실제 기록, `brief`는 담당 작업 하나의 요약, `resume`은 전체 상태 조회다. 배포는 검증한 릴리즈의 [적용 직전 검사](../shared/skills/jarvis-deployment/SKILL.md#적용-직전-실행-차단)를 거친다.

```text
$jarvis-workflow 알림 태그가 겹치는 문제를 수정하고 검증해줘.
$jarvis-workflow LOCAL-1 작업을 중단한 지점부터 이어서 마무리해줘.
```

조율자는 작업을 시작할 때 필요한 프로젝트 규칙과 관련 실패 이력을 찾는다. 중단한 작업은 결과에 표시된 작업 ID로 재개할 수 있다.

| 공통 스킬 | 실행 시점과 동작 |
|---|---|
| [jarvis-context](../shared/skills/jarvis-context/SKILL.md) | 착수·재개 시 구조, 공용 컴포넌트, 팔레트, API, 프로젝트 규칙, 테스트, 인프라 경로를 찾는다. 에이전트가 근거를 확인한 요약을 저장하고, 소스가 바뀐 주제만 다시 검토한다. |
| [jarvis-memory](../shared/skills/jarvis-memory/SKILL.md) | 단계마다 작업 목표, 다음 역할, 입력 파일, 검증 버전과 재시도 횟수를 저장한다. 이전에 같은 파일을 다룬 리뷰·QA에서 실패했다면 예방 방법과 회귀 시나리오를 다음 작업에 전달한다. |
| [jarvis-review](../shared/skills/jarvis-review/SKILL.md) | 수정본을 독립 리뷰어가 검토한다. 차단 결함은 해당 담당자에게 돌려보낸다. 리뷰를 통과한 버전만 별도 QA가 검증한다. |

기록은 각 체크아웃의 Git 디렉터리 아래 `jarvis/state.sqlite3`에 저장된다. 한 체크아웃에서 Codex와 Claude Code가 기록을 공유한다. Git이 없으면 `~/.local/state/jarvis/` 아래에서 프로젝트 경로로 구분한다. 재개할 때 HEAD나 지정 파일이 바뀌었다면 `stale`로 표시하고 새 검토를 요청한다. 동시에 들어온 이전 버전의 저장 요청은 거부한다.

프로젝트 루트에서 아래 명령으로 직접 조회할 수도 있다. `resume`은 저장 상태를 출력한다. 실제 작업은 위의 통합 호출로 이어간다.

```sh
M=.agents/skills/jarvis-workflow/scripts/memory.py
python3 -B "$M" list
python3 -B "$M" resume LOCAL-1
python3 -B "$M" recall public/push-notifications.js
```

## 에이전트 분업과 QA 재배정

```text
$jarvis-workflow 달력 알림을 누르면 해당 날짜가 이미 열린 창을 우선 사용하게 만들어줘. 검증까지 해줘.
```

통합 진입점은 현재 세션의 하위 에이전트 도구로 역할별 작업자를 호출한다. 조율자는 원래 요청과 제약, 작업 ID, 수정할 경로, 종료 지점을 전달하고 결과를 회수한다. 호스트가 위임을 지원하지 않으면 가능한 단계를 수행하고 독립 검토가 필요한 지점에 재개 조건을 기록한다.

| 담당 | 기능 개발에서 맡는 일 | 다음 단계에 전달하는 결과 |
|---|---|---|
| [기획](../shared/skills/jarvis-workflow/references/planner.md) | 요구사항과 예외를 명세화 | `spec.md`와 ID가 붙은 인수 조건 |
| [아키텍트](../shared/skills/jarvis-workflow/references/architect.md) | 기술 계약, 작업 범위, 선후 관계 결정 | `plan.md`, `tasks.md`, 조건별 담당 작업 ID |
| [디자이너](../shared/skills/jarvis-workflow/references/designer.md) | 사용자 흐름과 상태별 화면 설계 | 시안·디자인 명세, 컴포넌트·토큰, 검증 조건 |
| [직군별 개발](../shared/skills/jarvis-workflow/references/developer.md) | 작업별 구현, 자체 테스트, 명세 대비 누락 확인 | 변경 경로와 검증 대상 버전 |
| [리뷰](../shared/skills/jarvis-review/SKILL.md) | 계약 위반, 회귀 위험, 권한 경계와 테스트 누락 검토 | 조건별 판정과 근거, 실패 시 예방 방법 |
| [QA](../shared/skills/jarvis-workflow/references/qa.md) | 명세 확정 직후 설계와 병렬로 시나리오 준비, 구현 후 `jarvis-verify` 실행 | 조건별 기대값·관찰값·증거와 실패 원인 |

### 어떤 직군이 참여하나

조율자가 요청과 프로젝트 근거를 보고 작업을 나누면 [직군 배정 코드](../shared/skills/jarvis-workflow/scripts/team.py)가 담당자와 추가 자문 역할을 정한다. 사용자는 직군명이나 작업 ID를 미리 정할 필요가 없다.

| 작업 또는 관측 근거 | 담당 범위 |
|---|---|
| 화면·브라우저 동작 | [프론트엔드](../shared/skills/jarvis-workflow/references/frontend.md)가 공용 컴포넌트와 팔레트를 사용해 구현한다. [디자이너](../shared/skills/jarvis-workflow/references/designer.md)가 UX와 시각적 기준을 정한다. |
| 모듈 간 책임 변경·기술 부채 | [Tech Lead](../shared/skills/jarvis-workflow/references/tech-lead.md)가 영향과 변경 순서를 검토한다. 한 모듈의 작은 리팩터링은 담당 개발자가 진행한다. |
| API·비즈니스 로직·앱 쿼리 | [백엔드](../shared/skills/jarvis-workflow/references/backend.md)가 맡고 앱 쿼리는 [DBA](../shared/skills/jarvis-workflow/references/dba.md)가 함께 살핀다. |
| 스키마·마이그레이션·DB 상태 | DBA가 [쿼리·인덱스](../shared/skills/jarvis-db-query/SKILL.md), [이행·복구 계획](../shared/skills/jarvis-db-change/SKILL.md), [잠금·연결·용량](../shared/skills/jarvis-db-health/SKILL.md) 중 필요한 단계만 실행한다. 변경 요청에서만 지정된 로컬 DB 파일을 수정한다. |
| 공통 개발·운영 절차 | [DevOps Engineer](../shared/skills/jarvis-devops/SKILL.md)의 `devops` 플로우에서 요청한 영역별로 담당 스킬과 필수 QA 조건을 선택한다. |
| 배포·클라우드 선언 | [DevOps](../shared/skills/jarvis-workflow/references/devops.md)가 배포 입력과 선언을 맡고, 공급자 리소스는 [클라우드 담당](../shared/skills/jarvis-workflow/references/cloud.md)이 검토한다. |
| 운영 장애·지연 | [SRE](../shared/skills/jarvis-workflow/references/sre.md)가 영향을 분석하고 증거에 따라 DBA·백엔드·DevOps 등을 호출하도록 조율자에게 요청한다. |
| 접근 제어·병목·비용 | 해당 근거가 있을 때 [보안](../shared/skills/jarvis-workflow/references/security.md), [성능](../shared/skills/jarvis-workflow/references/performance.md), [비용](../shared/skills/jarvis-workflow/references/cost.md) 담당자가 자문한다. |
| README 작성·갱신 | [문서화 담당자](../shared/skills/jarvis-workflow/references/documentation.md)가 실제 구현과 사용 절차를 대조하고 해당 문서만 편집한다. |

예를 들어 화면·앱 쿼리·마이그레이션이 필요한 기능이라면 조율자가 다음처럼 [작업 인계](../shared/skills/jarvis-memory/SKILL.md)에 배정 정보를 넣는다.

```json
{
  "work": {"W1": "ui", "W2": "query", "W3": "migration"},
  "required": {"화면": "W1", "조회": "W2", "기존데이터": "W3"},
  "signals": ["access"]
}
```

`owners`는 W1 프론트, W2 백엔드, W3 DBA다. DBA가 W2의 쿼리도 검토한다. UI/UX와 보안은 자문만 맡는다. 실제 호출 후 조율자는 `assignees`에 작업별 에이전트 ID를 저장한다. 조회 구현만 실패하면 W2의 백엔드 에이전트에게 돌아가며, 해당 세션이 끝났다면 같은 직군에 인계한다. 직군 정보가 없는 이전 기록도 기존 개발 담당자로 재개할 수 있다.

### 같은 개발자가 여러 업무를 맡는 방법

조율자는 **어떤 부분을 바꾸는지**로 직군을 정하고 **무엇을 달성해야 하는지**로 업무별 스킬과 QA 조건을 고른다. 예를 들어 백엔드 개발자 한 명이 독립된 두 작업을 맡으면 다음처럼 기록한다.

```json
{
  "work": {"R1": "service", "P1": "service"},
  "activities": {"R1": "refactor", "P1": "performance"}
}
```

두 작업의 담당은 모두 백엔드다. R1에서는 구조 개선을 확인하고 P1에서는 성능 담당자가 측정을 돕는다. P1의 목표만 미달하면 P1을 해당 개발자에게 돌려보낸다. 재검증에서는 두 작업의 조건을 모두 유지한다.

| 업무 유형 | 검증 기준 |
|---|---|
| 신규 기능 `feature` | 명세의 인수 조건과 예외 동작 |
| 버그 수정 `fix` | 동일 입력의 수정 전 재현과 수정 후 해소 |
| 리팩터링 `refactor` | 기존 동작 유지와 목표한 구조 변화 |
| 성능 개선 `performance` | 결과 일치, 같은 지표·단위·부하에서의 실측 개선과 지정 목표 달성 |
| 기술 부채 `debt` | 기존 동작 유지와 지정한 부채 제거 |
| 보안 개선 `security` | 보호 동작과 정상 사용자 경로의 회귀 검사 |
| 디자인 `design` | 상태별 흐름, 접근성, 공용 컴포넌트와 토큰의 일치 |

설치한 프로젝트에서 `python3 -B .agents/skills/jarvis-workflow/scripts/team.py`를 실행하면 담당 직군별 업무와 공통 스킬 목록을 확인할 수 있다. Claude Code는 `.claude/skills`를 사용한다. [인계와 QA 입력 예시](../shared/skills/jarvis-workflow/references/activities.md)

### 검증과 재배정

이슈는 QA의 재현에서 시작해 필요할 때 기획·설계를 부른다. 인프라 검증은 설계와 DevOps가 릴리스 입력을 추적하고 QA가 로컬에서 확인한다. 검증만 요청하면 실패를 보고하고 종료한다. 각 플로우를 이름으로 직접 호출해 기존 단계별 절차를 실행할 수도 있다.

리뷰 또는 QA에서 실패하면 조율자는 요구사항 충돌은 기획, 계약 오류는 설계, 코드나 문서 오류는 해당 작업의 작성자, 테스트 오류는 QA에 돌려보낸다. 수정 후에는 실패한 항목과 나머지 필수 회귀 항목을 새 버전에서 다시 확인한다. 미실행 항목이 있거나 이전 버전의 결과가 섞이면 완료할 수 없다. 같은 실패에 새 근거가 없으면 중단하고, 자동 재배정은 리뷰와 QA를 합쳐 요청당 최대 두 번 수행한다. [인계 형식과 판정 절차](../shared/skills/jarvis-workflow/references/dispatch.md)

Jarvis 루트에서 아래 명령으로 두 클라이언트의 설치본에 대해 담당자 선택, 재검증, 차단 조건을 테스트할 수 있다.

```sh
python3 -m unittest discover -s tests -p 'test_qa_routing.py' -v
python3 -m unittest discover -s tests -p 'test_workflow_state.py' -v
```

## 상태 전이와 반복 실패

```mermaid
stateDiagram-v2
    [*] --> review: 수정본 인계
    review --> qa: 독립 리뷰 통과
    qa --> done: 전체 통과
    review --> reassign: 재작업
    qa --> reassign: 재작업
    reassign --> review: 수정본 인계
    review --> blocked: 재배정 불가
    qa --> blocked: 재배정 불가
    blocked --> review: 새 근거 또는 변경
    done --> [*]
```

위 그림은 수정본을 제출한 뒤의 대표 경로다. [memory.py](../shared/skills/jarvis-workflow/scripts/memory.py)의 `SAVE_NEXT`가 저장 가능한 단계를 제한한다. 구현이 필요한 작업은 기획 단계에서 바로 리뷰로 건너뛸 수 없다. 기획 문서 자체가 산출물인 프로젝트 기준 작업에서는 기획자가 리뷰를 요청할 수 있다. 변경 작업은 리뷰가 통과해야 QA로 넘어간다. 검증 전용 요청은 QA에서 바로 시작할 수 있고 미통과 시 `reported`로 종료한다.

[route_qa.py](../shared/skills/jarvis-workflow/scripts/route_qa.py)는 같은 작업에서 버전, 시나리오 ID, 실패 유형, 기대값, 관찰값, 증거가 모두 같으면 `repeated_failure`로 차단한다. 다른 항목이 재배정돼도 차단된 항목은 다음 검증에서 제외할 수 없다. 이전 버전에서 저장한 작업은 새 코드로 판정한 실패부터 비교한다.

## 자동 테스트

[GitHub Actions](../.github/workflows/test.yml)는 push와 pull request에서 Python 3.10과 3.13으로 테스트한다. Gitleaks 8.30.1의 체크섬을 확인한 뒤 실제 훅 테스트를 실행한다. 로컬에서 전체 테스트를 실행하려면 Gitleaks를 PATH에 두거나 `GITLEAKS_BIN`을 지정한다.

```sh
python3 -B -m unittest discover -s tests -v
```

## 공통 스킬

모든 플로우는 [jarvis-verify](../shared/skills/jarvis-verify/SKILL.md)에 **대상 버전, 시나리오, 기대 결과**를 전달한다. 이슈는 재현 기록, 기능은 명세의 인수 조건, 인프라는 환경별 릴리스 입력과 리소스 관계, 운영 진단은 관측 구간과 검증할 주장, 문서화는 README의 명령·예시와 링크를 사용한다. 검증은 항목별 실제값, 판정(통과·실패·미실행), 실행 증거를 반환한다. 프론트 하네스에서는 실제 화면의 공용 컴포넌트와 프로젝트 색상 팔레트 적용 여부도 확인한다.

## 새 플로우 추가

1. `flows/<이름>/skills/jarvis-<이름>-workflow/SKILL.md`에 진입점을 만든다. 스킬 폴더명과 frontmatter의 `name`을 일치시키고, 시작 조건·단계별 인계·실패 시 돌아갈 곳·종료 조건을 적는다.
2. 전용 단계는 같은 플로우의 `skills/` 아래에 각각 둔다. 여러 플로우가 같은 입력과 결과를 쓰는 단계는 `shared/skills/`에 한 번 정의하고 스킬 이름으로 호출한다. 모든 스킬 이름은 설치 경로에서 고유해야 한다.
3. 대상 프로젝트에 복사할 기본 설정이 있으면 `flows/<이름>/project/` 아래에 설치될 상대 경로 그대로 둔다. 설치기는 플로우와 스킬을 디렉터리에서 찾는다.
4. 통합 진입점에 새 목적·스킬 이름·설치 옵션과 단계별 역할 배정을 추가하고, 루트 README의 목록에 반영한다.
5. 빈 프로젝트에 `python3 jarvis.py init /path/to/project --flow <이름>`으로 설치해 전용 단계와 공통 스킬을 확인한다.
