# 작업 기록과 역할별 절차

[Jarvis README](../README.md)

## 작업 시작과 재개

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
| [설계](../shared/skills/jarvis-workflow/references/architect.md) | 계약, 작업 범위, 선후 관계 결정 | `plan.md`, `tasks.md`, 조건별 담당 작업 ID |
| [개발](../shared/skills/jarvis-workflow/references/developer.md) | 할당된 범위의 구현, 자체 테스트, 명세 대비 누락 확인 | 변경 경로와 검증 대상 버전 |
| [리뷰](../shared/skills/jarvis-review/SKILL.md) | 계약 위반, 회귀 위험, 권한 경계와 테스트 누락 검토 | 조건별 판정과 근거, 실패 시 예방 방법 |
| [QA](../shared/skills/jarvis-workflow/references/qa.md) | 명세 확정 직후 설계와 병렬로 시나리오 준비, 구현 후 `jarvis-verify` 실행 | 조건별 기대값·관찰값·증거와 실패 원인 |

이슈는 QA의 재현에서 시작해 필요할 때 기획·설계를 부른다. 인프라 검증은 설계가 릴리스 입력을 추적하고 QA가 로컬에서 확인한다. 검증만 요청하면 실패를 보고하고 종료한다. 각 플로우를 이름으로 직접 호출해 기존 단계별 절차를 실행할 수도 있다.

리뷰 또는 QA에서 실패하면 조율자는 **요구사항 충돌은 기획, 계약 오류는 설계, 구현 결함은 해당 작업의 개발 담당자, 테스트 오류는 QA**에 돌려보낸다. 예를 들어 A1만 구현 결함으로 실패하면 A1의 증거를 담당자에게 전달하고, 수정 후에는 A1과 나머지 필수 회귀 항목을 새 버전에서 다시 확인한다. 미실행 항목이 있거나 이전 버전의 결과가 섞이면 완료할 수 없다. 같은 실패에 새 근거가 없으면 중단하고, 자동 재배정은 리뷰와 QA를 합쳐 요청당 최대 두 번 수행한다. [인계 형식과 판정 절차](../shared/skills/jarvis-workflow/references/dispatch.md)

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

위 그림은 수정본을 제출한 뒤의 대표 경로다. [memory.py](../shared/skills/jarvis-workflow/scripts/memory.py)의 `SAVE_NEXT`가 저장 가능한 단계를 제한한다. 기획 단계에서 바로 리뷰로 건너뛸 수 없다. 변경 작업은 리뷰가 통과해야 QA로 넘어간다. 검증 전용 요청은 QA에서 바로 시작할 수 있고 미통과 시 `reported`로 종료한다.

[route_qa.py](../shared/skills/jarvis-workflow/scripts/route_qa.py)는 같은 작업에서 버전, 시나리오 ID, 실패 유형, 기대값, 관찰값, 증거가 모두 같으면 `repeated_failure`로 차단한다. 다른 항목이 재배정돼도 차단된 항목은 다음 검증에서 제외할 수 없다. 이전 버전에서 저장한 작업은 새 코드로 판정한 실패부터 비교한다.

## 자동 테스트

[GitHub Actions](../.github/workflows/test.yml)는 push와 pull request에서 Python 3.10과 3.13으로 테스트한다. Gitleaks 8.30.1의 체크섬을 확인한 뒤 실제 훅 테스트를 실행한다. 로컬에서 전체 테스트를 실행하려면 Gitleaks를 PATH에 두거나 `GITLEAKS_BIN`을 지정한다.

```sh
python3 -B -m unittest discover -s tests -v
```

## 공통 스킬

세 플로우는 [jarvis-verify](../shared/skills/jarvis-verify/SKILL.md)에 **대상 버전, 시나리오, 기대 결과**를 전달한다. 이슈 플로우는 재현 기록에서, 기능 플로우는 명세의 인수 조건에서, 인프라 플로우는 환경별 릴리스 입력과 기대하는 리소스 관계에서 이 입력을 얻는다. 검증은 항목별 실제값, 판정(통과·실패·미실행), 실행 증거를 반환한다. 프론트 하네스에서는 실제 화면의 공용 컴포넌트와 프로젝트 색상 팔레트 적용 여부도 확인한다.

## 새 플로우 추가

1. `flows/<이름>/skills/jarvis-<이름>-workflow/SKILL.md`에 진입점을 만든다. 스킬 폴더명과 frontmatter의 `name`을 일치시키고, 시작 조건·단계별 인계·실패 시 돌아갈 곳·종료 조건을 적는다.
2. 전용 단계는 같은 플로우의 `skills/` 아래에 각각 둔다. 여러 플로우가 같은 입력과 결과를 쓰는 단계는 `shared/skills/`에 한 번 정의하고 스킬 이름으로 호출한다. 모든 스킬 이름은 설치 경로에서 고유해야 한다.
3. 대상 프로젝트에 복사할 기본 설정이 있으면 `flows/<이름>/project/` 아래에 설치될 상대 경로 그대로 둔다. 설치기는 플로우와 스킬을 디렉터리에서 찾는다.
4. 통합 진입점에 새 목적·스킬 이름·설치 옵션과 단계별 역할 배정을 추가하고, 루트 README의 목록에 반영한다.
5. 빈 프로젝트에 `python3 jarvis.py init /path/to/project --flow <이름>`으로 설치해 전용 단계와 공통 스킬을 확인한다.
