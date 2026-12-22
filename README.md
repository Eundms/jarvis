# Jarvis 개발·운영 워크플로

Codex에서는 `$jarvis-workflow <요청>`, Claude Code에서는 `/jarvis-workflow <요청>`으로 시작한다. 조율자가 플로우를 선택하고 필요한 역할에 작업을 배정한다. 요청한 단계까지 실행한 뒤 검증 결과와 재작업 내역을 보고한다. [통합 진입점](shared/skills/jarvis-workflow/SKILL.md) · [통합 워크스페이스](#통합-워크스페이스)

## 요청을 어떻게 나눌까?

```mermaid
flowchart TD
    A["jarvis-workflow"] --> T["규모·위험·필요 직군 판단"] --> B{"무엇을 하려는가?"}
    B -->|기존 동작 복구| I["이슈 처리"]
    B -->|새 동작 추가| F["기능 개발"]
    B -->|동작 유지와 개선| M["유지보수"] --> D
    B -->|화면 설계| V["디자인"] --> R
    B -->|기획과 디자인 시스템 관리| S["프로젝트 기준"] --> R
    B -->|장애 분석| O["읽기 전용 운영 진단"] --> Q
    B -->|README 갱신| W["문서화"] --> R
    B -->|브랜치·PR·CI/CD·공통 규칙| E["DevOps Engineer가 요청한 절차만 선택"]
    E -->|정책과 자동화 변경| R
    E -->|점검만 요청| Q
    B -->|버전과 릴리즈 준비| L["릴리즈 매니저가 후보 확정"] --> Q
    B -->|환경별 배포 관리| P["DevOps가 QA를 통과한 후보 확인"]
    P --> P1["환경별 승인·적용·상태 확인 기록"]
    B -->|배포 선언 확인| K["인프라"]
    I --> I1["증상 확인 → 티켓 → 재현"]
    F --> F1["Spec Kit 명세 → 계획 → 작업 분할"]
    K --> K1["환경별 values와 리소스 연결 추적"]
    I1 -->|수정 요청| D["코드 또는 선언 변경"]
    F1 -->|구현 요청| D
    K1 -->|변경 요청| D
    D --> R["독립 리뷰"]
    R -->|통과| Q["QA 검증"]
    K1 -->|검증만 요청| Q
```

**재현까지만** 요청하면 재현 결과에서, **명세까지만** 요청하면 명세에서 멈춘다. 검증만 요청한 경우 실패해도 파일을 수정하지 않는다.

## 어떤 작업에 몇 명을 배정할까?

조율자가 요청과 프로젝트 근거를 읽고 [작업 규모와 위험](shared/skills/jarvis-workflow/references/adaptive.md)을 판단한다. 예를 들어 일반 버튼 오타는 FE가 바로 확인한다. 로그인 버튼의 같은 오타는 인증 위험을 먼저 확인한다. 구현 변경은 항상 독립 리뷰와 별도 QA가 검증한다.

| 등급 | 대표 사례 | 처리 방법 |
|---|---|---|
| S | 단일 화면·문서의 오타 | 같은 직군의 수정·검증을 기존 Jira 단계에 묶는다. |
| M | 일반 API 결함 | 원래 담당 직군과 필요한 자문만 부른다. |
| L | 신규 기능·여러 저장소·릴리즈 | 계약과 의존 순서를 확인하고 독립된 작업을 병렬로 진행한다. |
| XL | 인증·결제·개인정보·운영 데이터·이행·아키텍처·운영 배포 | 영향과 복구 방법을 검토하고 위험별 필수 QA를 추가한다. |
| Incident | 운영 장애 | SRE가 읽기 전용으로 진단한다. 실제 수정과 복구는 별도 인계한다. |

평소에는 `$jarvis-workflow`에 자연어로 요청한다. 개발자가 직접 시험할 때는 Jarvis 루트에서 아래 명령으로 [예시 입력](examples/adaptive.json)을 확인한다. 티켓 생성이나 작업 저장 없이 배정 결과를 출력한다.

```sh
./jarvis plan examples/adaptive.json
```

같은 담당자에게 여러 작업을 묶을 때 `./jarvis brief LOCAL-1 FE-1 /path/to/project`로 해당 담당 작업의 인계만 조회한다. 두 ID는 실제 저장된 작업과 담당 작업 ID로 바꾼다. 리뷰와 QA는 전체 조건을 사용한다. 기존 설치는 `./jarvis update /path/to/project`로 갱신한다.

## 통합 워크스페이스

**이미 연결한 vvue에서는 상위 폴더 `~/vvue`를 열고 한 번만 요청한다.** [처음 연결하는 경우](#처음-연결하기)에는 아래 설치 절차부터 진행한다.

```text
$jarvis-workflow 추억 목록에 날짜 필터를 추가해줘. 프론트와 API를 함께 수정하고 GitOps는 영향만 확인해줘. 배포는 하지 마.
```

조율자가 하나의 작업 ID로 담당자를 나누고, 여러 저장소에 걸친 변경에는 통합 검증을 추가한다. 등록한 저장소만 참여하며 브랜치·커밋·Git 훅은 저장소별로 유지한다.

### 다른 저장소에서 이어가기

아래 셸 명령은 모두 **Jarvis 저장소 루트**에서 실행한다. `status`에서 미완료 작업의 `job` 값을 찾아 예시 ID `LOCAL-1`을 바꾼다.

```sh
root="$HOME/vvue"
./jarvis status "$root"
./jarvis resume LOCAL-1 "$root/vvue-be-refactoring"
```

`resume`은 인계 내용을 **조회**한다. 상위와 백엔드에서 같은 작업의 `rev`와 다음 단계 `next`가 일치한다. 실제로 이어가려면 백엔드 폴더를 열고 `$jarvis-workflow LOCAL-1 이어서 진행해줘`라고 요청한다. Claude Code에서는 첫 단어를 `/jarvis-workflow`로 바꾼다.

| 조회 결과 | 다음 행동 |
|---|---|
| `stale: true` | 대상 저장소의 HEAD나 검증 파일이 바뀌었다. 변경 범위를 확인하고 새 버전으로 재검증한다. |
| 저장 중 `rev` 충돌 | 다른 작업자가 먼저 저장했다. `resume`으로 최신 인계를 읽고 차이를 반영한다. |
| `legacy: true` | 연결 전 기록은 `폴더명:작업ID`로 원본 DB에서 읽기만 한다. 후속 작업은 새 ID로 시작한다. |

### 처음 연결하기

Git을 초기화하지 않은 상위 폴더 바로 아래에 독립된 Git 저장소가 두 개 이상 있어야 한다. 검증 버전에 각 대상 저장소의 HEAD를 포함하므로 첫 작업을 저장하기 전에 해당 저장소에 커밋이 하나 이상 있는지 확인한다. 아래 예시는 상위와 세 저장소에 같은 버전의 Jarvis를 설치한다. 기존 설치는 `update`로 갱신한다.

```sh
root="$HOME/vvue"
for dir in "$root" "$root/vvue-fe-refactoring" "$root/vvue-be-refactoring" "$root/k8s-gitops"; do
  if [ -f "$dir/.jarvis/installed.json" ]; then
    ./jarvis update "$dir"
  else
    ./jarvis init "$dir"
  fi
  ./jarvis doctor "$dir"
done
```

각 폴더에서 `설치 확인 완료`를 확인하고 `.jarvis/config.json`의 [티켓 설정](docs/setup.md#티켓-설정)을 일치시킨다. 모두 새로 설치했다면 기본값 `local`로 연결할 수 있다. Jira를 사용한다면 상위와 모든 저장소에서 같은 `site_url`과 `project_key`를 지정한다. 인증 정보는 넣지 않는다.

```sh
root="$HOME/vvue"
./jarvis workspace "$root" \
  --member frontend=vvue-fe-refactoring \
  --member backend=vvue-be-refactoring \
  --member gitops=k8s-gitops
./jarvis status "$root"
```

`workspace`는 별칭과 폴더명의 연결을 출력한다. `status`는 공유 작업과 연결 전 기록을 함께 보여 주며, 기록이 없으면 `[]`를 출력한다. 상위에서 검증 파일을 지정할 때는 `vvue-fe-refactoring/README.md`처럼 실제 폴더명으로 시작한다.

- **보관 범위** — [공유 상태](shared/skills/jarvis-memory/SKILL.md)는 상위 `.jarvis/state.sqlite3`에 저장한다. 작업 인계·리뷰·QA·배포 기록은 같은 컴퓨터에서만 공유한다. 설치 파일을 로컬에만 두려면 각 저장소의 `.git/info/exclude`에 `/.jarvis/workspace-member.json`과 설치한 스킬 파일 경로를 추가한다.
- **연결 복구** — 상위 `.jarvis/workspace.json`, `.jarvis/workspace-id.json` 또는 저장소별 `.jarvis/workspace-member.json` 중 하나가 누락되면 기존 별칭과 폴더명으로 위 `workspace` 명령을 다시 실행한다. 분리하려면 작업을 멈추고 공용 DB와 상위 연결 파일을 함께 백업해 옮긴 뒤 각 저장소의 연결 파일을 해제한다.

## 처음 사용하기

Python 3.10 이상에서 Jarvis 저장소로 이동한 뒤, 이미 존재하는 대상 프로젝트 경로를 지정한다.

```sh
python3 jarvis.py init /path/to/project
```

대상 프로젝트를 열고 Codex에서는 아래처럼 호출한다. Claude Code에서는 첫 단어를 `/jarvis-workflow`로 바꾼다.

```text
$jarvis-workflow 일정 수정 후 상대 화면에 이전 시간이 남아. 재현까지만 해줘.
$jarvis-workflow 공유 일정을 CSV로 내보내고 싶어. 명세까지만 만들어줘.
$jarvis-workflow 기존 화면과 기능 정책, 디자인 시스템을 정리하고 다음 개발 작업이 참조하도록 연결해줘.
$jarvis-workflow 앱 차트의 Service가 올바른 Pod를 선택하는지 배포 없이 확인해줘.
$jarvis-workflow 프론트와 백엔드의 브랜치 전략과 PR 보호 규칙을 비교하고 공통안을 만들어줘.
$jarvis-workflow 이번 vvue 릴리즈 버전을 제안하고 프론트·백엔드·GitOps 후보의 QA 결과와 롤백 계획을 확인해줘.
$jarvis-workflow 릴리즈 작업 REL-21의 스테이징 배포 기록을 확인하고 운영 배포 전에 남은 조건만 알려줘.
```

| 하나만 설치할 때 붙이는 옵션 | 시작 전 확인할 사항 |
|---|---|
| [`--flow issue`](flows/issue/skills/jarvis-issue-workflow/SKILL.md) | 기본값은 로컬 초안이다. 외부 티켓을 쓰려면 [프로젝트 설정](docs/setup.md#티켓-설정)을 확인한다. |
| [`--flow feature`](flows/feature/skills/jarvis-feature-workflow/SKILL.md) | 대상 프로젝트에 GitHub Spec Kit을 연동한다. |
| [`--flow infra`](flows/infra/skills/jarvis-infra-workflow/SKILL.md) | Helm 차트와 환경별 입력을 준비한다. 로컬 렌더링으로 실제 Pod 상태까지 확인할 수는 없다. |
| [`--flow standards`](flows/standards/skills/jarvis-standards-workflow/SKILL.md) | 기획자와 디자이너가 화면·기능 정책과 공용 UI 규칙을 정리한다. |
| [`--flow design`](flows/design/skills/jarvis-design-workflow/SKILL.md) | 상태별 화면과 접근성, 구현 인계 사항을 설계한다. |
| [`--flow maintenance`](flows/maintenance/skills/jarvis-maintenance-workflow/SKILL.md) | 리팩터링과 성능 개선의 변경 전후를 비교한다. |
| [`--flow sre`](flows/sre/skills/jarvis-sre-workflow/SKILL.md) | SRE와 DBA 등 관련 직군이 관측 자료를 읽기 전용으로 진단한다. |
| [`--flow docs`](flows/docs/skills/jarvis-docs-workflow/SKILL.md) | README의 명령과 예시를 실제 코드와 대조한다. |

## DevOps Engineer에게 어떤 일을 맡길까?

[`$jarvis-workflow`](shared/skills/jarvis-devops/SKILL.md)가 요청한 결과에 맞춰 아래 업무를 조합한다. 한 가지를 요청하면 해당 스킬과 공통 검증만 선택한다. 모든 플로우에 포함되며 기존 설치는 `./jarvis update /path/to/project`로 갱신한다.

| 요청 | DevOps Engineer의 산출물 |
|---|---|
| [FE·BE 브랜치 전략](shared/skills/jarvis-branch-strategy/SKILL.md) | 저장소별 분기점, PR 대상, 호환 순서와 긴급 수정 경로 |
| [GitHub 브랜치 보호와 PR 정책](shared/skills/jarvis-pr-policy/SKILL.md) | 실제 보호 범위, 승인·필수 검사·예외와 병합 판정표 |
| [Jenkins 환경별 파이프라인](shared/skills/jarvis-jenkins/SKILL.md) | 환경별 입력, 빌드·승격, 승인·중단 조건 |
| [Jira 릴리즈 버전](shared/skills/jarvis-jira-version/SKILL.md) | 프로젝트와 버전 ID 확인, 티켓별 수정 버전 변경안 |
| [릴리즈 노트 자동 생성](shared/skills/jarvis-release-notes/SKILL.md) | 여러 저장소의 Git 범위에서 생성한 Markdown 초안과 Jira 키 후보 |
| [운영 배포와 롤백 절차](shared/skills/jarvis-deployment-procedure/SKILL.md) | 운영 점검표, 실패 분기, 복구 기준과 재검증 방법 |
| [Codex 공통 작업 규칙](shared/skills/jarvis-codex-rules/SKILL.md) | 저장소별 `AGENTS.md`의 공통 지침과 개별 검증 명령 |

```text
$jarvis-workflow Jenkins의 환경별 승격 조건과 운영 롤백 절차를 실행 없이 점검해줘.
$jarvis-workflow 직전 배포와 이번 후보의 FE·BE 커밋으로 릴리즈 노트를 만들고 Jira 수정 버전과 대조해줘.
$jarvis-workflow 기존 AGENTS.md를 보존하면서 프론트와 백엔드의 Codex 작업 규칙을 통일해줘.
```

릴리즈 매니저가 제품 버전과 포함 범위를 확정한다. DevOps Engineer는 그 근거를 Jira와 연결하고 노트 초안을 생성한다. 예를 들어 vvue Jenkins #112에서 #113까지의 웹 이력에는 이미 배포한 달력 변경의 병합도 들어 있었다. 생성기는 기준 커밋이 직접 부모이고 파일 트리가 같은 이 병합을 따로 표시했다. 새 키 후보는 KAN-225와 KAN-231이었다.

정책 점검이나 초안 생성만으로 원격 설정 변경, 병합, 버전 게시 또는 배포가 실행되지는 않는다. 실제 운영 작업은 아래 배포 관리에서 릴리즈 ID와 별도 승인 근거를 확인한다.

## 릴리즈와 버전은 누가 관리할까?

[릴리즈 매니저](shared/skills/jarvis-workflow/references/release-manager.md)는 기존 버전 정책에 따라 제품 버전을 제안하고 각 저장소의 커밋과 빌드 결과를 후보 하나로 묶는다. 포함 티켓과 변경 내역, 배포 순서와 롤백 계획도 관리한다. 모든 플로우에 포함되며 기존 설치는 `./jarvis update /path/to/project`로 갱신한다.

독립 QA는 [같은 후보](shared/skills/jarvis-release/SKILL.md)의 호환성과 인수 조건, 복구 절차를 검증한다. 실패나 미검증 항목이 있으면 출시를 보류한다. 후보가 바뀌면 다시 검증한다. 태그 생성·게시·배포·공지는 명시적인 요청이 있을 때만 진행한다.

## 환경별 배포는 어떻게 관리할까?

QA를 통과한 릴리즈 작업 ID를 기준으로 [DevOps가 배포를 관리](shared/skills/jarvis-deployment/SKILL.md)한다. 예를 들어 스테이징에서 실제 버전과 서비스 상태를 확인해야 운영 환경의 승인 단계로 넘어갈 수 있다. 장애가 발생하면 진행을 멈추고 롤백 승인, 복구 대상과 복구 결과를 기록한다.

설치한 프로젝트 루트에서 아래처럼 기록을 조회한다. `REL-21`은 실제 릴리즈 작업 ID로 바꾼다. Claude Code에서는 `.agents` 대신 `.claude`를 쓴다.

```sh
python3 -B .agents/skills/jarvis-workflow/scripts/deployment.py status REL-21
```

이 명령은 현재 체크아웃에 저장한 이력을 보여준다. 실제 환경의 최신 상태는 배포 시스템과 관측 자료에서 확인한다. 배포와 롤백은 조율자가 각각 명시적으로 허용받은 범위에서만 실행한다.

Jenkins에서는 빌드와 실제 적용을 분리한다. [적용 직전 검사](shared/skills/jarvis-deployment/SKILL.md#적용-직전-실행-차단)의 `deployment.py begin`이 승인, QA 근거, 실제 후보와 앞선 환경을 다시 대조해 한 실행만 통과시킨다. 명령이 성공한 경우에만 다음 적용 단계를 실행하도록 파이프라인에 연결한다. Jarvis 설치만으로 기존 Jenkins 작업이 바뀌지는 않는다.

## Jira에서 사용자 요구와 커밋을 연결하는 방법

에픽은 사용자가 달성할 목표, 스토리는 검증할 행동 하나를 담는다. 조율자는 기존 티켓을 먼저 찾고, 필요한 직군마다 산출물을 맡을 **Task**를 만든다. 각 Task의 실행 단계는 **Subtask**로 나눈다. JAR에서는 스토리와 Task가 같은 에픽의 직접 자식이므로 두 티켓을 `Relates`로 연결한다.

예를 들어 Jarvis의 **JAR-8**은 사용자 요구에서 코드 변경과 검증 결과까지 추적하는 에픽이다. **JAR-9**는 진행 중인 직군별 작업으로만 커밋할 수 있어야 한다는 스토리다. 이 스토리에 아래 네 Task를 연결했다.

| 직군별 Task | 단계별 Subtask |
|---|---|
| JAR-10 기획 · 티켓 구성과 완료 기준 | JAR-14 연결 규칙 확정 → JAR-15 워크플로와 양식에 반영 |
| JAR-11 개발 · 티켓 검사 훅 | JAR-16 Jira 관계 검증 → JAR-17 기존 훅 연동 |
| JAR-12 QA · 유효하지 않은 커밋 차단 검증 | JAR-18 회귀 테스트 작성 → JAR-19 Git 동작과 통합 결과 확인 |
| JAR-13 문서화 · 설치와 운영 안내 | JAR-20 README와 가이드 갱신 → JAR-21 예제와 링크 확인 |

**Jarvis 자체를 새로 클론했다면** [Jira 조회 인증](docs/setup.md#jira-조회-인증)을 준비하고 저장소 루트에서 한 번 실행한다. Gitleaks가 PATH에 있으면 `--gitleaks`와 경로를 생략한다.

```sh
./jarvis install-hooks . --gitleaks /path/to/gitleaks
```

커밋 제목은 **진행 중인 Task 키**로 시작한다. 편집기가 열리기 전에 제목을 검사하므로 `git commit -m "[JAR-11] 티켓 검사 훅 연동"`처럼 실제 담당 Task 키와 설명을 함께 지정한다. 푸시할 때도 티켓을 다시 확인하므로 푸시가 끝날 때까지 Task를 진행 중으로 유지한다. 티켓을 확인할 수 없거나 관계가 잘못되면 Git 작업이 중단된다.

[프로젝트별 설정과 차단 원인](docs/setup.md#jira-커밋-검사) · [기존 훅과 Gitleaks 보존](docs/setup.md#로컬-gitleaks-커밋푸시-훅)

## 기획 의도와 디자인 시스템을 어떻게 지킬까?

기획자가 화면별 흐름과 기능 정책을, 디자이너가 팔레트와 공용 컴포넌트 사용 규칙을 관리한다. 이미 명세가 있으면 원문을 유지한다. `docs/jarvis/standards.json`에 적용 경로와 참조 관계를 등록하면 개발·리뷰·QA가 같은 버전을 대조한다. 초안은 자동 적용하지 않는다. 기준별 근거가 누락되거나 검증 도중 문서가 바뀌면 완료가 차단된다.

[기준 작성과 재사용](docs/workflow.md#프로젝트의-기획-의도와-디자인-시스템-유지하기) · [기준 목록 예시](shared/skills/jarvis-workflow/references/standards.md) · [업무별 검증](docs/workflow.md#같은-개발자가-여러-업무를-맡는-방법)

Jarvis 저장소에서 다음 명령으로 파일별 적용 기준을 미리 확인할 수 있다. 작업 기록을 생성하지 않는다.

```sh
./jarvis refs /path/to/project src/search/page.tsx
```

`direct`는 해당 경로에 등록한 기준이고 `standards`는 연결된 기준까지 포함한 확정 문서다. `drafts`에는 적용하지 않은 초안이 표시된다.

[vvue 추억 지도 사례](docs/examples.md#vvue-화면별-기획과-디자인-시스템)에서는 프론트에서 화면·기능·디자인 기준 6개, 백엔드에서 기능 정책 3개를 같은 명령으로 확인했다.

[설치·업그레이드와 Git 훅](docs/setup.md) · [vvue 실행 사례와 검증 범위](docs/examples.md)

## 설치와 작업 관리

Jarvis 저장소에서 아래 명령을 실행한다. 프로젝트 경로를 생략하면 현재 폴더를 사용한다.

```sh
./jarvis list /path/to/project            # 두 클라이언트에 설치한 스킬
./jarvis doctor /path/to/project          # 설정, 파일 변경, 도구 확인
./jarvis update /path/to/project          # 설치한 플로우만 갱신
./jarvis status /path/to/project          # 작업 ID와 다음 단계
./jarvis resume LOCAL-1 /path/to/project  # 인계 내용과 버전 변경 여부 조회
```

## 설치한 뒤 누가 실행할까?

```mermaid
flowchart TD
    S["shared/skills · 공통 절차"] --> J["jarvis.py init"]
    F["flows · 선택한 작업별 스킬과 설정"] --> J
    J --> C["Codex · .agents/skills"]
    J --> L["Claude Code · .claude/skills"]
    J --> P["대상 프로젝트 설정"]
    C --> W["메인 에이전트가 jarvis-workflow 지침 실행"]
    L --> W
    W --> A["역할별 작업 배정"]
    W --> M["memory.py · 인계 저장과 재개"]
    M --> DB[("체크아웃 또는 통합 워크스페이스의 SQLite")]
    W --> E["deployment.py · 환경별 배포 기록"] --> DB
    M --> R["route_qa.py · 검증 결과 판정"]
```

[설치기](jarvis.py)는 파일을 복사하면 종료한다. 이후 [조율자](shared/skills/jarvis-workflow/SKILL.md)가 [프로젝트 규칙](shared/skills/jarvis-context/SKILL.md)과 실패 이력을 확인한다. 두 클라이언트는 같은 체크아웃에서 기록을 공유하며, [통합 워크스페이스](#통합-워크스페이스)에 연결하면 상위와 모든 멤버에서 같은 작업을 이어간다.

## 수정본이 QA에서 실패하면?

```mermaid
flowchart TD
    A["수정본"] --> R{"독립 리뷰"}
    R -->|통과| Q{"별도 QA가 필수 조건 전체 검증"}
    Q -->|같은 버전에서 모두 통과| D["완료 · 증거와 작업 ID 보고"]
    R -->|결함| T{"원인과 재시도 여건 확인"}
    Q -->|실패| T
    T -->|재작업 가능| O["요구사항 → 기획 / 계약 → 설계 / 디자인 → 디자이너<br/>구현 → 개발 / 테스트 → QA"]
    O -->|수정본 다시 제출| A
    T -->|반복 실패 · 원인 불명 · 한도 도달| B["중단 사유와 재개 조건 기록"]
    Q -->|미실행 항목만 남음| B
```

[리뷰](shared/skills/jarvis-review/SKILL.md)와 [QA](shared/skills/jarvis-verify/SKILL.md)를 합쳐 자동 재배정은 최대 두 번이다. 동일한 버전에서 같은 증거로 같은 실패가 반복되면 해당 항목의 재배정을 멈춘다. 독립 검토를 맡길 수 없으면 해당 단계에서 멈춘다.

작업을 이어가려면 보고받은 ID를 사용한다. 재개 시 HEAD나 지정 파일이 바뀌면 `stale`로 표시되므로 검증 대상을 다시 확인한다.

```text
$jarvis-workflow LOCAL-1 작업을 중단한 지점부터 이어서 마무리해줘.
```

[작업 조회 명령·역할별 인계·새 플로우 추가](docs/workflow.md) · [판정 코드](shared/skills/jarvis-workflow/scripts/route_qa.py) · [테스트](tests/)

## 브랜치 정책과 릴리즈 승격

[실행 절차](shared/skills/jarvis-workflow/references/release-flow.md) · [VVUE 설정 예시](examples/vvue/policy.json)

워크스페이스와 각 앱에 설정을 `.jarvis/policy.json`으로 설치하고 앱 루트마다 `./jarvis install-hooks 경로 --branches`를 실행한다. Jira 검사기와 Gitleaks가 필요하다. 정책을 사용하지 않는 프로젝트는 기존 절차를 유지한다. GitHub 보호 규칙은 별도 적용한다. VVUE의 PR 검사 파일은 공통 pr.yml과 각 앱의 steps를 순서대로 연결하고 branches.py와 policy.json을 .github/jarvis에 둔다. 최초 설치 예외는 기존 정책 파일이 없는 기준 브랜치에서만 사용한다.

VVUE에서는 신뢰된 워크스페이스에서 `python3 .jarvis/promote.py REL-130 2 observed.json /path/to/isolated-gitops`를 실행한다. PyYAML, Helm, 로그인한 regctl과 별도의 깨끗한 기준 커밋 복제본이 필요하다. 이 명령은 begin을 포함하며 변경된 이미지의 소스 라벨과 다이제스트를 확인하고 복사한 뒤 대상 values만 준비한다. GitOps push, 실제 동기화 확인과 verify는 권한이 분리된 절차로 수행한다. 운영 배포에 기존 재빌드 작업을 사용하지 않는다.

### 프로젝트별 릴리즈 매니저

워크스페이스에서 `python3 -B .agents/skills/jarvis-workflow/scripts/release_ops.py plan 0.2.0`으로 변경·유지 대상과 차단 사유를 확인한다. [설정과 실행 예시](shared/skills/jarvis-workflow/references/release-flow.md)에 따라 GitOps, GitHub Actions, 외부 QA 중 하나를 선택한다. VVUE 기본값은 ci → seoul이며 운영 이력 파일과 PyYAML, GitHub CLI가 필요하다. 기본 GitHub 검사 이름은 기존 보호 정책과 호환된다.
