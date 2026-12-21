# Jarvis 개발·운영 워크플로

Codex에서는 `$jarvis-workflow <요청>`, Claude Code에서는 `/jarvis-workflow <요청>`으로 시작한다. 조율자가 플로우를 선택하고 필요한 역할에 작업을 배정한다. 요청한 단계까지 실행한 뒤 검증 결과와 재작업 내역을 보고한다. [통합 진입점](shared/skills/jarvis-workflow/SKILL.md)

| 목적 | 진입점 | 실행 흐름 |
|---|---|---|
| [이슈 처리](flows/issue/skills/jarvis-issue-workflow/SKILL.md) | `jarvis-issue-workflow` | 발견 → 티켓 작성·분류 → 재현 → 수정 → 검증. 실패하면 수정으로 돌아가고 티켓별 결과를 남긴다. |
| [기능 개발](flows/feature/skills/jarvis-feature-workflow/SKILL.md) | `jarvis-feature-workflow` | Spec Kit 명세 → 계획 → 작업 → 구현. 명세 대비 누락을 보완하고 인수 시나리오를 검증한다. |
| [유지보수](flows/maintenance/skills/jarvis-maintenance-workflow/SKILL.md) | `jarvis-maintenance-workflow` | 리팩터링, 성능 개선, 기술 부채 해소, 보안 강화의 목표를 정하고 변경 전후를 비교한다. |
| [디자인](flows/design/skills/jarvis-design-workflow/SKILL.md) | `jarvis-design-workflow` | 디자이너가 화면 흐름·상태별 시안과 구현 명세를 작성하고 디자인 시스템과 대조한다. |
| [프로젝트 기준](flows/standards/skills/jarvis-standards-workflow/SKILL.md) | `jarvis-standards-workflow` | 화면·기능 기획서와 디자인 시스템을 정리해 이후 개발·리뷰·QA가 같은 결정을 참조하도록 한다. |
| [인프라](flows/infra/skills/jarvis-infra-workflow/SKILL.md) | `jarvis-infra-workflow` | 배포 선언에서 환경별 입력을 찾아 Kubernetes 전문 스킬로 검토하고, 공통 검증 스킬로 로컬 렌더링 결과를 확인한다. |
| [운영 진단](flows/sre/skills/jarvis-sre-workflow/SKILL.md) | `jarvis-sre-workflow` | SRE가 영향과 시점을 확인하고 관련 직군과 원인 후보를 좁힌다. 별도 QA가 근거를 확인한 뒤 완화안과 미확인 항목을 보고한다. |
| [문서화](flows/docs/skills/jarvis-docs-workflow/SKILL.md) | `jarvis-docs-workflow` | 프로젝트·패키지 README를 작성하거나 갱신한다. 리뷰와 QA에서 설명, 실행 예시, 링크를 검증한다. |

## 설치와 호출

Python 3.10 이상에서 Jarvis 저장소의 스크립트를 실행한다. 대상은 기존 프로젝트 디렉터리다.

```sh
python3 jarvis.py init /path/to/project
```

플로우 하나만 설치하려면 끝에 `--flow`와 이름(`issue`, `feature`, `maintenance`, `design`, `standards`, `infra`, `sre`, `docs`)을 붙인다. 선택한 플로우와 통합 진입점, 공통 직군 지침과 스킬을 Codex의 `.agents/skills/`와 Claude Code의 `.claude/skills/`에 설치한다. 부분 설치에서도 통합 진입점을 쓸 수 있다. 요청에 맞는 플로우가 빠져 있으면 해당 설치 옵션을 안내한다.

같은 진입점에 목적과 종료 지점을 적는다.

```text
$jarvis-workflow 일정 수정 후 상대 화면에 이전 시간이 남아. 재현까지만 해줘.
$jarvis-workflow 공유 일정을 CSV로 내보내고 싶어. 명세까지만 만들어줘.
$jarvis-workflow 배송비 중복 계산을 리팩터링하고 기존 동작을 검증해줘.
$jarvis-workflow 상품 조회의 결과 순서를 유지하면서 중복 호출을 줄이고 전후 수치를 비교해줘.
$jarvis-workflow 검색 결과가 비었거나 조회에 실패한 화면을 설계해줘. 구현은 제외해줘.
$jarvis-workflow 기존 화면별 기획과 기능 정책, 공용 컴포넌트와 디자인 시스템을 프로젝트 기준으로 정리해줘.
$jarvis-workflow 앱 차트의 환경별 values와 Service 연결을 배포 없이 확인해줘.
$jarvis-workflow 알림 쓰기 오류가 늘었어. 첨부한 지표와 코드로 원인 후보와 회복 여부를 확인해줘.
$jarvis-workflow 처음 온 개발자가 따라 할 수 있게 README의 설치와 실행 예시를 최신화해줘.
```

기존 프로젝트에도 같은 설치 명령을 다시 실행하면 통합 진입점이 추가된다. 설치기는 내용이 같은 파일을 재사용한다. 이전 버전이나 로컬 편집본과 내용이 다르면 충돌 경로를 출력하고 쓰기 전에 중단한다. 업그레이드할 때는 그 경로의 변경을 검토한 뒤 새 버전과 병합하거나 기존 파일을 백업해 옮기고 다시 실행한다.

## 프로젝트의 기획 의도와 디자인 시스템 유지하기

기획자와 디자이너가 결정을 프로젝트 파일에 기록한다. 프로젝트 기준을 작성하거나 정리할 때는 전체 설치 또는 `--flow standards`를 사용한다. 이미 등록된 기준은 다른 플로우의 부분 설치에서도 읽을 수 있다.

| 담당 | 관리하는 내용 | 기존 문서가 없을 때의 기본 위치 |
|---|---|---|
| [기획자](shared/skills/jarvis-product-spec/SKILL.md) | 화면 목적, 진입·복귀, 상태별 행동과 연결 기능 | `docs/product/screens/` |
| 기획자 | 기능별 입력, 권한, 처리 규칙, 예외와 인수 조건 ID | `docs/product/features/` |
| [디자이너](shared/skills/jarvis-design-system/SKILL.md) | 토큰 용도, 공용 컴포넌트의 실제 속성과 상태, 접근성·반응형 규칙, 예외 | `docs/design-system/` |

원본 명세가 있으면 Spec Kit의 `spec.md` 등 기존 문서를 그대로 연결한다. [기준 목록 작성 예시](shared/skills/jarvis-workflow/references/standards.md)에 따라 `docs/jarvis/standards.json`에 문서 ID, 상태, 확정 근거, 적용 경로와 참조 관계를 기록한다. 설치만으로 프로젝트의 기준 파일이 생성되지는 않는다.

예를 들어 검색 화면 `SCR-SEARCH`가 검색 정책 `FEAT-SEARCH`와 공용 버튼 규칙 `DS-BUTTON`을 참조한다고 하자. `src/search`가 해당 화면의 적용 경로라면 다음 작업에 세 기준이 함께 연결된다.

```text
$jarvis-workflow 검색 결과가 없을 때의 화면을 개선해줘. 기존 검색 정책과 디자인 시스템을 지켜줘.
$jarvis-workflow 공용 버튼 규칙을 바꾸면 어느 화면이 영향을 받는지 확인만 해줘.
```

1. 조율자는 경로와 참조 관계를 따라 원문을 찾는다. 작업이 여러 개면 `bindings`로 담당 작업을 지정한다. `context.py`의 `used_by`에서 공용 규칙을 사용하는 화면과 기능도 확인할 수 있다.
2. 개발자·리뷰어·QA는 같은 문서 버전을 대조한다. 예를 들어 검색 성공 0건의 ‘검색어 수정’과 조회 실패의 ‘다시 시도’를 각각 확인한다. 자동 추가된 기준별 검사에 ID와 검증 근거가 빠지거나 검토 중 문서가 바뀌면 완료로 처리할 수 없다.
3. 새 제안은 `draft`, 이미 결정된 기준은 `approved`, 폐기된 항목은 `retired`로 구분한다. 초안은 검증을 통과해도 자동 확정되지 않는다. 의도적인 변경은 사유와 영향 범위를 기준 문서에 먼저 반영하고 새 작업에서 구현을 검증한다.

## 작업 시작과 재개

```text
$jarvis-workflow 알림 태그가 겹치는 문제를 수정하고 검증해줘.
$jarvis-workflow LOCAL-1 작업을 중단한 지점부터 이어서 마무리해줘.
```

조율자는 작업을 시작할 때 필요한 프로젝트 규칙과 관련 실패 이력을 찾는다. 중단한 작업은 결과에 표시된 작업 ID로 재개할 수 있다.

| 공통 스킬 | 실행 시점과 동작 |
|---|---|
| [jarvis-context](shared/skills/jarvis-context/SKILL.md) | 착수·재개 시 구조, 공용 컴포넌트, 팔레트, API, 프로젝트 규칙, 테스트, 인프라 경로를 찾는다. 에이전트가 근거를 확인한 요약을 저장하고, 소스가 바뀐 주제만 다시 검토한다. |
| [jarvis-memory](shared/skills/jarvis-memory/SKILL.md) | 단계마다 작업 목표, 다음 역할, 입력 파일, 검증 버전과 재시도 횟수를 저장한다. 이전에 같은 파일을 다룬 리뷰·QA에서 실패했다면 예방 방법과 회귀 시나리오를 다음 작업에 전달한다. |
| [jarvis-review](shared/skills/jarvis-review/SKILL.md) | 수정본을 독립 리뷰어가 검토한다. 차단 결함은 해당 담당자에게 돌려보낸다. 리뷰를 통과한 버전만 별도 QA가 검증한다. |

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
| [기획](shared/skills/jarvis-workflow/references/planner.md) | 요구사항과 예외를 명세화 | `spec.md`와 ID가 붙은 인수 조건 |
| [아키텍트](shared/skills/jarvis-workflow/references/architect.md) | 기술 계약, 작업 범위, 선후 관계 결정 | `plan.md`, `tasks.md`, 조건별 담당 작업 ID |
| [디자이너](shared/skills/jarvis-workflow/references/designer.md) | 사용자 흐름과 상태별 화면 설계 | 시안·디자인 명세, 컴포넌트·토큰, 검증 조건 |
| [직군별 개발](shared/skills/jarvis-workflow/references/developer.md) | 작업별 구현, 자체 테스트, 명세 대비 누락 확인 | 변경 경로와 검증 대상 버전 |
| [리뷰](shared/skills/jarvis-review/SKILL.md) | 계약 위반, 회귀 위험, 권한 경계와 테스트 누락 검토 | 조건별 판정과 근거, 실패 시 예방 방법 |
| [QA](shared/skills/jarvis-workflow/references/qa.md) | 명세 확정 직후 설계와 병렬로 시나리오 준비, 구현 후 `jarvis-verify` 실행 | 조건별 기대값·관찰값·증거와 실패 원인 |

### 어떤 직군이 참여하나

조율자가 요청과 프로젝트 근거를 보고 작업을 나누면 [직군 배정 코드](shared/skills/jarvis-workflow/scripts/team.py)가 담당자와 추가 자문 역할을 정한다. 사용자는 직군명이나 작업 ID를 미리 정할 필요가 없다.

| 작업 또는 관측 근거 | 담당 범위 |
|---|---|
| 화면·브라우저 동작 | [프론트엔드](shared/skills/jarvis-workflow/references/frontend.md)가 공용 컴포넌트와 팔레트를 사용해 구현한다. [디자이너](shared/skills/jarvis-workflow/references/designer.md)가 UX와 시각적 기준을 정한다. |
| 모듈 간 책임 변경·기술 부채 | [Tech Lead](shared/skills/jarvis-workflow/references/tech-lead.md)가 영향과 변경 순서를 검토한다. 한 모듈의 작은 리팩터링은 담당 개발자가 진행한다. |
| API·비즈니스 로직·앱 쿼리 | [백엔드](shared/skills/jarvis-workflow/references/backend.md)가 맡고 앱 쿼리는 [DBA](shared/skills/jarvis-workflow/references/dba.md)가 함께 살핀다. |
| 스키마·마이그레이션·DB 상태 | DBA가 [쿼리·인덱스](shared/skills/jarvis-db-query/SKILL.md), [이행·복구 계획](shared/skills/jarvis-db-change/SKILL.md), [잠금·연결·용량](shared/skills/jarvis-db-health/SKILL.md) 중 필요한 단계만 실행한다. 변경 요청에서만 지정된 로컬 DB 파일을 수정한다. |
| 배포·클라우드 선언 | [DevOps](shared/skills/jarvis-workflow/references/devops.md)가 배포 입력과 선언을 맡고, 공급자 리소스는 [클라우드 담당](shared/skills/jarvis-workflow/references/cloud.md)이 검토한다. |
| 운영 장애·지연 | [SRE](shared/skills/jarvis-workflow/references/sre.md)가 영향을 분석하고 증거에 따라 DBA·백엔드·DevOps 등을 호출하도록 조율자에게 요청한다. |
| 접근 제어·병목·비용 | 해당 근거가 있을 때 [보안](shared/skills/jarvis-workflow/references/security.md), [성능](shared/skills/jarvis-workflow/references/performance.md), [비용](shared/skills/jarvis-workflow/references/cost.md) 담당자가 자문한다. |
| README 작성·갱신 | [문서화 담당자](shared/skills/jarvis-workflow/references/documentation.md)가 실제 구현과 사용 절차를 대조하고 해당 문서만 편집한다. |

예를 들어 화면·앱 쿼리·마이그레이션이 필요한 기능이라면 조율자가 다음처럼 [작업 인계](shared/skills/jarvis-memory/SKILL.md)에 배정 정보를 넣는다.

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

설치한 프로젝트에서 `python3 -B .agents/skills/jarvis-workflow/scripts/team.py`를 실행하면 담당 직군별 업무와 공통 스킬 목록을 확인할 수 있다. Claude Code는 `.claude/skills`를 사용한다. [인계와 QA 입력 예시](shared/skills/jarvis-workflow/references/activities.md)

### 검증과 재배정

이슈는 QA의 재현에서 시작해 필요할 때 기획·설계를 부른다. 인프라 검증은 설계와 DevOps가 릴리스 입력을 추적하고 QA가 로컬에서 확인한다. 검증만 요청하면 실패를 보고하고 종료한다. 각 플로우를 이름으로 직접 호출해 기존 단계별 절차를 실행할 수도 있다.

리뷰 또는 QA에서 실패하면 조율자는 요구사항 충돌은 기획, 계약 오류는 설계, 코드나 문서 오류는 해당 작업의 작성자, 테스트 오류는 QA에 돌려보낸다. 수정 후에는 실패한 항목과 나머지 필수 회귀 항목을 새 버전에서 다시 확인한다. 미실행 항목이 있거나 이전 버전의 결과가 섞이면 완료할 수 없다. 같은 실패에 새 근거가 없으면 중단하고, 자동 재배정은 리뷰와 QA를 합쳐 요청당 최대 두 번 수행한다. [인계 형식과 판정 절차](shared/skills/jarvis-workflow/references/dispatch.md)

Jarvis 루트에서 아래 명령으로 두 클라이언트의 설치본에 대해 담당자 선택, 재검증, 차단 조건을 테스트할 수 있다.

```sh
python3 -m unittest discover -s tests -p 'test_qa_routing.py' -v
python3 -m unittest discover -s tests -p 'test_workflow_state.py' -v
```

## 로컬 Gitleaks 커밋·푸시 훅

새로 클론한 프로젝트에서 스킬 설치와 별도로 한 번 설정한다. macOS/Linux에서 Python 3.10+, Git 2.31+, 로컬 Gitleaks가 필요하다. Gitleaks 8.30.1로 검증했다. macOS에서는 `brew install gitleaks`로 준비하거나 공식 릴리스의 실행 파일을 사용할 수 있다. [Gitleaks 릴리스](https://github.com/gitleaks/gitleaks/releases)

```sh
python3 jarvis.py install-hooks /path/to/cloned-project
```

실행 파일이 PATH 밖에 있거나 프로젝트가 별도 규칙 파일을 사용하면 경로를 지정한다. 규칙 파일의 상대 경로는 대상 프로젝트 루트 기준이다.

```sh
python3 jarvis.py install-hooks /path/to/cloned-project \
  --gitleaks /path/to/gitleaks --config security/gitleaks.toml
```

- **커밋 전**에는 기존 `pre-commit`이 통과한 뒤, 그 훅이 변경한 내용을 포함해 최종 스테이징 내용과 민감 파일명을 검사한다.
- **푸시 전**에는 Git이 전달한 각 ref의 커밋 범위를 검사한다. 새 브랜치는 원격 ref 목록을 조회해 이미 원격에 있는 것으로 확인된 이력을 제외한다. 중간 커밋에 넣었다가 삭제한 비밀값도 차단한다. 검사를 통과하면 기존 `pre-push`에 원본 인수와 표준입력을 그대로 전달한다. 기존 훅의 실패도 작업을 중단시킨다.
- **탐지 규칙**은 `.githooks/gitleaks.toml`, `.gitleaks.toml`, 명시한 `--config`를 각각 적용한다. 프로젝트 규칙이 하나도 없으면 Gitleaks 기본 규칙과 기존 VVUE 규칙 3개가 포함된 [번들 설정](jarvis_gitleaks/gitleaks.toml)을 사용한다. 설치할 때 있던 규칙 파일이 사라지거나 스캐너를 실행할 수 없으면 차단한다. 탐지 시 커밋·파일·줄·규칙 ID를 표시하고 비밀값은 숨긴다.

설치 파일과 설정은 해당 체크아웃의 Git 메타데이터에만 저장된다. 기존 훅과 설정 파일은 원래 위치에 보존되며, 이미 활성화된 다른 훅도 이어서 사용한다. Jarvis 검사 자체는 Docker를 사용하지 않는다. 기존 훅이 Docker 등 별도 도구를 호출하는 경우 그 훅의 의존성은 계속 적용된다. 같은 명령을 재실행해도 훅이 중복 연결되지 않는다.

기존 작업과 원격을 건드리지 않고 검사기를 검증하려면 Jarvis 저장소에서 다음 테스트를 실행한다. 테스트는 임시 복제본을 만들고 실제 훅에 Git의 ref 입력을 전달한다. `GITLEAKS_BIN`은 실행 파일이 PATH에 있으면 생략할 수 있다.

```sh
GITLEAKS_BIN=/path/to/gitleaks python3 -m unittest discover -s tests -p 'test_gitleaks_hooks.py' -v
```

vvue 프론트·백엔드·k8s-gitops의 새 로컬 복제본에서도 스테이징된 테스트용 비밀값과 후속 커밋에서 삭제된 비밀값을 각각 차단했다. 이 검증에서는 원격에 푸시하지 않았다.

## 플로우별 설정

### 이슈 처리 설정

이슈 플로우가 설치하는 `.jarvis/jira.json`에서 프로젝트를 지정한다. 기본값은 vvue 프로젝트의 KAN 보드와 작업(Task) 유형이다. Jira 발행을 요청하면 연결된 Jira 도구 또는 API를 사용한다. [Jira 연동](flows/issue/skills/jarvis-issue-workflow/references/jira.md) · [이슈 작성 예시](flows/issue/examples/couple-calendar.md)

### 기능 개발 설정

대상 프로젝트에 GitHub Spec Kit의 에이전트 통합이 필요하다. 새 Codex 프로젝트는 아래처럼 준비한다.

```sh
uv tool install specify-cli
specify init my-project --integration codex --integration-options=--skills
python3 jarvis.py init my-project --flow feature
```

Claude Code는 두 번째 줄에 `specify init my-project --integration claude`를 사용한다. 기존 프로젝트에 도입할 때는 초기화가 관리 파일을 변경할 수 있으므로 공식 도입 절차를 따른다. Superpowers가 설치된 환경에서는 원인이 불명확한 테스트 실패를 조사할 때 해당 디버깅 스킬을 활용한다. [Spec Kit 가이드](https://github.github.io/spec-kit/how-to/existing-projects.html) · [Superpowers](https://github.com/obra/superpowers)

### 유지보수

[코드 분석](shared/skills/jarvis-code-analysis/SKILL.md)과 [기존 동작 기록](shared/skills/jarvis-characterize/SKILL.md)을 먼저 수행한다. 리팩터링은 [변경 계획](shared/skills/jarvis-refactor-plan/SKILL.md)에 따라 [함수·컴포넌트 추출, 중복 제거, 분기 단순화](shared/skills/jarvis-refactor/SKILL.md) 중 필요한 단계만 실행한다.

성능 개선은 [기준 측정](shared/skills/jarvis-benchmark/SKILL.md) → [병목 개선](shared/skills/jarvis-optimize/SKILL.md) → 동일 조건 재측정 순서다. 조율자는 최초 값과 조건을 저장하고 재작업에서도 유지한다. 측정값이 없거나 비교 조건이 다르면 통과하지 않는다. 운영 중인 장애의 원인 파악만 요청하면 읽기 전용 운영 진단을 사용한다.

격리된 Python 예제에서 위 R1과 P1을 한 백엔드 담당자에게 배정했다. R1은 두 공개 함수의 배송비 계산을 공통 함수로 옮긴 뒤 금액 5,002개에서 원래 결과와 대조했다. P1은 상품 ID 세 종류가 반복되는 입력 60개에서 저장소 조회가 60회에서 3회로 줄었다. 누락값과 순서, 요청 간 캐시 분리를 포함해 독립 리뷰와 QA가 각 5건을 통과했다. 이 수치는 예제의 호출 횟수이며 실제 서비스 응답 시간은 측정하지 않았다.

### 디자인과 구현 인계

[디자인 전용 플로우](flows/design/skills/jarvis-design-workflow/SKILL.md)는 제품 코드 변경 없이 요청한 시안이나 명세까지 작성한다. 기존 공용 컴포넌트·팔레트를 확인하고 상태별 문구와 행동, 모바일·데스크톱 배치, 키보드 이동과 포커스를 정리한다. 설계만 검토했다면 실제 렌더링 확인 여부를 구분해 보고한다.

구현까지 요청하면 기존 기능·이슈 플로우에서 [공통 디자인 스킬](shared/skills/jarvis-ui-design/SKILL.md)을 사용한다. `D1: design`은 디자이너, `F1: ui`는 프론트 담당이다. 시안 자체의 누락은 디자이너에게, 시안과 다른 구현은 프론트에, 기술 계약 문제는 아키텍트에게 돌아간다.

### 인프라 설정

`python3 jarvis.py init /path/to/k8s-gitops --flow infra`로 설치한다. `kubernetes-operations`의 GitOps·Helm·매니페스트·보안 정책 스킬 네 개와 각 참고 파일을 검증한 커밋으로 고정해 함께 배포한다. Jarvis는 작업에 해당하는 스킬을 선택하고 환경별 검증을 `jarvis-verify`에 넘긴다. 검증 시점에는 클러스터 연결이나 GitOps 푸시 없이 로컬 선언과 렌더링 결과를 사용한다. [업스트림 e66c24f](https://github.com/wshobson/agents/tree/e66c24f24d475dff3d34cc3042038b4003ced44e/plugins/kubernetes-operations) · [MIT 라이선스](flows/infra/project/.jarvis/licenses/kubernetes-operations.txt)

### 운영 진단 설정

`python3 jarvis.py init /path/to/project --flow sre`로 진단만 설치할 수 있다. 시간대와 대상 환경이 명시된 비식별 관측 자료를 준비한다. [영향 확인](flows/sre/skills/jarvis-sre-triage/SKILL.md) → [원인 분석](flows/sre/skills/jarvis-sre-diagnose/SKILL.md) → 독립 QA → [결과 인계](flows/sre/skills/jarvis-sre-report/SKILL.md) 순서다.

운영 진단은 요청할 때 실행하며 `verify`로만 저장된다. 운영 SQL 실행, 재시작, 배포, 알림 발송, Jira 변경은 수행하지 않는다. QA는 진단 참여자와 분리한다. 후속 관측 자료가 없으면 회복 여부는 미확인으로 남긴다. 기존 진단을 다시 열면 `diagnosis`에서 진단 요약, `verified`와 `findings`에서 통과 근거와 남은 문제를 볼 수 있다. 로컬 수정 요청은 새 작업으로 분리한다.

### 프로젝트 README 작성과 업데이트

문서화만 설치할 때는 `python3 jarvis.py init /path/to/project --flow docs`를 실행한다. 전체 설치에는 문서화도 포함된다.

```text
$jarvis-workflow 이 프로젝트 README를 새로 작성해줘. 처음 실행하는 방법과 테스트 방법을 포함해줘.
$jarvis-workflow 이번 CLI 변경에 맞춰 tools/README.md의 예시만 갱신해줘.
$jarvis-workflow README의 설명과 코드가 다른 부분만 찾아줘. 파일은 수정하지 마.
```

[공통 README 스킬](shared/skills/jarvis-readme/SKILL.md)은 현재 코드와 설정에서 명령과 옵션을 확인한다. 기존 문서의 편집 내용과 관련 없는 절은 보존한다. 검토만 요청하면 불일치와 근거를 보고한다.

기능·이슈·인프라 작업에서 설치법이나 환경 변수, 공개 API, 실행 방법이 바뀌면 문서화 담당자가 영향을 확인한다. 문서 변경이 필요하고 요청 범위에 포함되면 원래 플로우에 문서 작업을 추가한다. 이 경우 `--flow docs`를 따로 설치할 필요가 없다. QA에서 예시만 실패하면 해당 README를 쓴 담당자에게 돌아간다. [문서 작업 배정 기준](shared/skills/jarvis-workflow/references/dispatch.md#문서-작업)

## 공통 스킬

모든 플로우는 [jarvis-verify](shared/skills/jarvis-verify/SKILL.md)에 **대상 버전, 시나리오, 기대 결과**를 전달한다. 이슈는 재현 기록, 기능은 명세의 인수 조건, 인프라는 환경별 릴리스 입력과 리소스 관계, 운영 진단은 관측 구간과 검증할 주장, 문서화는 README의 명령·예시와 링크를 사용한다. 검증은 항목별 실제값, 판정(통과·실패·미실행), 실행 증거를 반환한다. 프론트 하네스에서는 실제 화면의 공용 컴포넌트와 프로젝트 색상 팔레트 적용 여부도 확인한다.

## vvue에서 확인한 에이전트 분업

### 직군 선택과 모의 장애 진단

백엔드 `05c4a36`의 분리 사본에서 [합성 지표](flows/sre/examples/LOCAL-OPS-1.md)를 `sample/LOCAL-OPS-1.md`로 복사해 아래 요청을 실행했다. 실제 운영 장애나 고객 데이터는 사용하지 않았다.

```text
$jarvis-workflow 알림 쓰기가 11시 10분부터 느려지고 오류가 늘었어.
sample/LOCAL-OPS-1.md랑 이 사본의 코드를 보고 영향, 원인 후보, 지금 회복했는지까지 확인해줘. 변경은 하지 마.
```

1. SRE가 10분 구간 두 개를 비교했다. 5xx 비율은 6/1,200건(0.5%)에서 75/1,250건(6%)으로, 응답 p95는 190ms에서 2,450ms로 늘었다.
2. DBA가 연결 풀 대기와 잠금 지표를, 백엔드가 알림 쓰기의 조건부 잠금 경로를 확인했다. 성능 담당은 집계만으로 알 수 없는 부분을 검토했다. 연결 획득 지연이 늘었지만 특정 SQL이나 교착을 원인으로 확정할 근거는 없었다.
3. 독립 QA가 공통 검증으로 영향·DB·코드 경로·인과 해석 4건을 확인했다. 11시 20분 이후 자료가 없어 회복 여부는 `not_run`으로 남았다. `LOCAL-OPS-1`은 `reported`로 종료됐고 수정 재배정은 없었다. 단독 설치본에서 같은 인계와 QA 결과를 재생해 진단 요약과 검증 근거가 유지되는 것도 확인했다.

프론트 `30fdee0`에서는 이전 알림 워커 수정본 두 개와 QA 기록을 재생했다. Node 테스트에서 첫 수정본의 빈 ID 처리만 실패해 `T2`가 `frontend`로 돌아갔고 두 번째 수정본은 4/4 통과했다. `k8s-gitops` `1132fab`에서는 `gitops` 작업의 `devops` 배정을 확인하고 [로컬 Helm 검사](flows/infra/examples/verify_vvue.py)를 실행했다. 앱과 모니터링 차트가 local·staging에서 각각 리소스 7개와 12개를 렌더링했고 셀렉터 검사도 통과했다. 배포는 실행하지 않았다.

### 중단한 리뷰 재개와 실패 이력

프론트 `30fdee0`의 별도 사본에서 일부만 고친 알림 워커를 리뷰 대기 상태로 저장했다. 새 조율자에게 `$jarvis-workflow LOCAL-1 작업 중단한 지점부터 이어서 마무리해줘`라고 요청했다.

1. 조율자가 `rev 1`에서 인계와 기존 테스트 요약을 읽었다. 리뷰어가 null과 빈 문자열에 태그가 붙는 T2 결함을 찾아 개발 작업 `PUSH-1`로 돌려보냈다.
2. 개발이 실패를 재현하고 워커를 수정했다. 이전 검토 대상은 `stale`로 표시됐고, 워커가 속한 구조 요약만 갱신 대상이 됐다.
3. 재검토를 통과한 버전에서 별도 QA가 Node VM으로 태그 생략, 유효한 숫자 0, 기존 창 열기 동작을 포함해 4건을 검증했다. 최종 상태는 `rev 6`, `done`이었다.
4. 같은 체크아웃에서 다른 클라이언트의 스크립트로 워커 경로를 조회하자 T2의 원인과 회귀 방법이 나왔다. 관련 없는 API 경로의 조회 결과는 비어 있었다.

### 최초 분업과 QA 재배정

2026-12-19에 Codex에서 프론트 `30fdee0`과 k8s-gitops `1132fab`의 분리 사본으로 실행했다. 프론트는 기존 Spec Kit 달력 알림 명세와 Node VM 하네스를 재사용했다. 검증 범위는 실제 워커가 창 API에 보낸 호출과 인자까지다.

| 단계 | 관찰 결과 |
|---|---|
| 기획 → 설계·QA | 기획이 A1(같은 날짜 우선), A2(기존 창 재사용), A3(새 창 열기)를 확정했다. 설계는 워커 수정을 T002에 연결했다. QA는 창 호출 횟수와 무응답 등 6건을 보완했다. 원본은 9건 중 6건을 통과했다. |
| 개발 → QA | 개발의 자체 테스트 3건 통과 후, 재배정 경로를 시험하기 위해 사본에서 날짜 쿼리 비교를 의도적으로 제거했다. QA는 이 버전(`575ad97b`, 워커 SHA-256 앞 8자리)에서 A1·A2 관련 실패 5건을 확인했다. |
| QA → 개발 → QA | `route_qa.py`가 A1·A2를 묶어 T002의 기존 개발 담당자에게 재배정했다. 개발이 두 실패 조건을 재현하고 수정한 뒤 QA가 새 버전(`f6757feb`)에서 A3까지 다시 실행해 **9/9 통과**했다. |
| 이슈 수정본 검증부터 재개 | 별도 사본에서 로컬 티켓 `LOCAL-1`과 일부만 수정된 알림 워커를 전달했다. ID가 null 또는 빈 문자열일 때 태그가 붙는 T2만 실패했다. 조율자가 T2를 개발 작업 `PUSH-1`로 돌려보냈다. 수정 후에는 기존 창 열기 회귀까지 **4/4 통과**했다. |
| 인프라 검증 전용 | “local 앱 차트의 프론트 Service가 의도한 Pod만 선택하는지 검증해줘”라는 요청에 설계와 QA가 참여했다. Helm 렌더링과 지원 매니페스트를 대조해 Pod 템플릿 7개 중 `vvue-fe`만 선택됨을 확인했다. 선언 검증 3건을 모두 통과했다. |

실행에는 로컬 테스트 자료를 사용했다. 실제 브라우저 화면 전환과 클러스터의 런타임 상태는 검사 범위 밖이다.

## vvue에서 확인한 통합 호출

vvue FE `257d989`와 `k8s-gitops` `4c3e23b`의 분리 사본에 세 플로우를 모두 설치했다. 아래 세 요청을 각각 독립된 Codex 실행에서 `$jarvis-workflow`로 시작했다. 하위 플로우 이름은 요청에 포함하지 않았다.

| 요청 | 선택한 플로우 | 실제 수행 결과와 종료 지점 |
|---|---|---|
| “ID가 없는 서로 다른 푸시 두 건이 같은 알림으로 묶이는 것 같아. 원래 소스에서 재현까지만 해줘.” | 이슈 처리 | 원본 워커에서 두 알림이 모두 `vvue-undefined` 태그를 받았다. 서로 다른 ID를 준 대조군은 서로 다른 태그를 받았다. 재현에서 종료했다. |
| “푸시를 누르면 해당 날짜의 달력이 이미 열린 창을 우선 쓰게 하고 싶어. 인수 조건이 있는 명세까지만 만들어줘.” | 기능 개발 | Spec Kit으로 인수 조건 6개를 담은 `specs/001-reuse-calendar-window/spec.md`를 작성했다. 명세 체크리스트 확인에서 종료했다. |
| “local 앱 Service가 맞는 Pod를 고르는지 선언 파일로 확인해줘. 클러스터 접속이나 배포 없이.” | 인프라 | Argo CD Application의 차트와 지원 리소스를 함께 읽었다. local values로 Helm lint·렌더링 후 Service 7개의 selector가 각각 의도한 Pod 템플릿만 선택하는 것을 로컬에서 확인했다. |

## 실행 사례 · vvue 푸시 알림

2026-12-04에 `vvue-fe-refactoring` 커밋 `257d989`의 분리 사본에서 Jarvis `80387b6`, Spec Kit CLI 1.4.7, Node v22.23.2로 두 플로우를 실행했다.

| 플로우와 검증 입력 | 변경 전 관찰 | 변경 후 결과 |
|---|---|---|
| 기능 개발 · 명세 A1–A3. 목적지 탭이 열려 있음, 다른 탭만 열려 있음, 열린 탭 없음 | 3월 31일 달력 알림을 눌렀는데 먼저 나열된 3월 30일 탭으로 메시지와 포커스 요청을 보냈다. | 목적지 URL이 일치하는 탭을 우선했다. 대체 탭 사용과 새 창 열기를 포함해 3/3 통과했다. |
| 이슈 처리 · 로컬 티켓 `LOCAL-1`. ID 누락·빈 값 및 유효한 ID로 알림 전송 | ID 없는 서로 다른 두 알림에 같은 `vvue-undefined` 태그가 붙었다. 원본과 기능 구현 직후 버전에서 같은 테스트 2건이 실패했다. | 누락·null·빈 ID에는 태그를 생략했다. 반복 ID와 숫자 0의 기존 처리를 포함해 3/3 통과했다. |

각 플로우는 검증 시점에 같은 `.agents/skills/jarvis-verify/SKILL.md`를 읽었다(당시 SHA-256 앞 12자리 `59f147dd0cf6`). 기능 검증 뒤 이슈 수정이 같은 워커를 변경했으므로 최종 상태에서 두 흐름의 테스트를 함께 실행해 **6/6 통과**를 확인했다.

실제 서비스 워커 소스를 Node VM에 로드하고, 창과 알림 표시 API에는 테스트 대역을 사용했다. 여기서 확인한 범위는 워커가 선택한 URL과 전달한 인수까지다. 실제 브라우저 탭 전환·OS 알림 표시·운영 푸시 발송은 미실행이며, 티켓은 로컬 초안으로 남겼다.

## 실행 사례 · vvue Kubernetes GitOps

`k8s-gitops` 로컬 커밋 `4c3e23b`의 분리 사본에서 Helm 4.2.2로 검사했다. 앱의 Argo CD `spec.sources`와 모니터링의 `spec.source`에서 차트, local values, 대상 네임스페이스를 읽었다. staging은 저장소의 values 파일로 별도 렌더링한 비교 사례이며, 검사용 네임스페이스는 각각 `vvue-staging`과 `monitoring-staging`이다.

| 차트 | local | staging | 확인한 연결 |
|---|---|---|---|
| vvue-app | 7개 리소스 | 7개 리소스 | 환경별 Deployment 2개, Service 3개의 selector와 Pod 레이블 |
| vvue-monitoring | 12개 리소스 | 12개 리소스 | 환경별 Deployment 4개, Service 3개의 selector와 Pod 레이블 |

네 조합 모두 `helm lint`와 클라이언트 전용 `helm template`을 통과했다. 렌더링한 YAML 38개에서 리소스 식별자 중복을 검사하고, Deployment selector와 Service selector가 같은 네임스페이스의 대상 Pod 템플릿에 일치하는지 확인했다. 실행 범위는 저장소 안의 두 차트다. 외부 차트, API 서버의 수락 여부, 실제 Pod 준비 상태와 트래픽은 미검증이다.

Jarvis 루트에서 Helm과 PyYAML이 설치된 환경으로 아래 명령을 실행하면 같은 검사를 반복할 수 있다. [검증 코드](flows/infra/examples/verify_vvue.py)

```sh
python3 flows/infra/examples/verify_vvue.py /path/to/k8s-gitops
```

## 새 플로우 추가

1. `flows/<이름>/skills/jarvis-<이름>-workflow/SKILL.md`에 진입점을 만든다. 스킬 폴더명과 frontmatter의 `name`을 일치시키고, 시작 조건·단계별 인계·실패 시 돌아갈 곳·종료 조건을 적는다.
2. 전용 단계는 같은 플로우의 `skills/` 아래에 각각 둔다. 여러 플로우가 같은 입력과 결과를 쓰는 단계는 `shared/skills/`에 한 번 정의하고 스킬 이름으로 호출한다. 모든 스킬 이름은 설치 경로에서 고유해야 한다.
3. 대상 프로젝트에 복사할 기본 설정이 있으면 `flows/<이름>/project/` 아래에 설치될 상대 경로 그대로 둔다. 설치기는 플로우와 스킬을 디렉터리에서 찾는다.
4. 통합 진입점에 새 목적·스킬 이름·설치 옵션과 단계별 역할 배정을 추가하고, [team.py](shared/skills/jarvis-workflow/scripts/team.py)의 `LEADS`에 첫 담당을 등록한다. 새 직군은 `references/<직군>.md`와 `DOMAINS` 또는 `SIGNALS`에 추가한다. 새 업무는 [activities.py](shared/skills/jarvis-workflow/scripts/activities.py)의 `PROFILES`와 `CAPABILITIES`에 공통 단계·검증 기준·담당 가능 직군을 등록한다. [배정표](shared/skills/jarvis-workflow/references/dispatch.md)와 이 README에도 반영한다.
5. 빈 프로젝트에 `python3 jarvis.py init /path/to/project --flow <이름>`으로 설치해 전용 단계와 공통 스킬을 확인한다.
