# Jarvis 개발 워크플로

Codex에서는 `$jarvis-workflow <요청>`, Claude Code에서는 `/jarvis-workflow <요청>`으로 시작한다. 통합 진입점이 작업 목적을 보고 아래 플로우를 선택한 뒤 요청한 단계까지 실행한다. 각 플로우를 이름으로 직접 호출할 수도 있다. [통합 진입점](shared/skills/jarvis-workflow/SKILL.md)

| 목적 | 진입점 | 실행 흐름 |
|---|---|---|
| [이슈 처리](flows/issue/skills/jarvis-issue-workflow/SKILL.md) | `jarvis-issue-workflow` | 발견 → 티켓 작성·분류 → 재현 → 수정 → 검증. 실패하면 수정으로 돌아가고 티켓별 결과를 남긴다. |
| [기능 개발](flows/feature/skills/jarvis-feature-workflow/SKILL.md) | `jarvis-feature-workflow` | Spec Kit 명세 → 계획 → 작업 → 구현. 명세 대비 누락을 보완하고 인수 시나리오를 검증한다. |
| [인프라](flows/infra/skills/jarvis-infra-workflow/SKILL.md) | `jarvis-infra-workflow` | 배포 선언에서 환경별 입력을 찾아 Kubernetes 전문 스킬로 검토하고, 공통 검증 스킬로 로컬 렌더링 결과를 확인한다. |

## 설치와 호출

Python 3.10 이상에서 Jarvis 저장소의 스크립트를 실행한다. 대상은 기존 프로젝트 디렉터리다.

```sh
python3 jarvis.py init /path/to/project
```

플로우 하나만 설치하려면 끝에 `--flow issue`, `--flow feature`, `--flow infra` 중 하나를 붙인다. 선택한 플로우와 통합 진입점, 공통 검증 스킬을 Codex의 `.agents/skills/`와 Claude Code의 `.claude/skills/`에 설치한다. 부분 설치에서도 통합 진입점을 쓸 수 있다. 요청에 맞는 플로우가 빠져 있으면 해당 설치 옵션을 안내한다.

같은 진입점에 목적과 종료 지점을 적는다.

```text
$jarvis-workflow 일정 수정 후 상대 화면에 이전 시간이 남아. 재현까지만 해줘.
$jarvis-workflow 공유 일정을 CSV로 내보내고 싶어. 명세까지만 만들어줘.
$jarvis-workflow 앱 차트의 환경별 values와 Service 연결을 배포 없이 확인해줘.
```

기존 프로젝트에도 같은 설치 명령을 다시 실행하면 통합 진입점이 추가된다. 설치기는 내용이 같은 파일을 재사용한다. 이전 버전이나 로컬 편집본과 내용이 다르면 충돌 경로를 출력하고 쓰기 전에 중단한다. 업그레이드할 때는 그 경로의 변경을 검토한 뒤 새 버전과 병합하거나 기존 파일을 백업해 옮기고 다시 실행한다.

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

### 인프라 설정

`python3 jarvis.py init /path/to/k8s-gitops --flow infra`로 설치한다. `kubernetes-operations`의 GitOps·Helm·매니페스트·보안 정책 스킬 네 개와 각 참고 파일을 검증한 커밋으로 고정해 함께 배포한다. Jarvis는 작업에 해당하는 스킬을 선택하고 환경별 검증을 `jarvis-verify`에 넘긴다. 검증 시점에는 클러스터 연결이나 GitOps 푸시 없이 로컬 선언과 렌더링 결과를 사용한다. [업스트림 e66c24f](https://github.com/wshobson/agents/tree/e66c24f24d475dff3d34cc3042038b4003ced44e/plugins/kubernetes-operations) · [MIT 라이선스](flows/infra/project/.jarvis/licenses/kubernetes-operations.txt)

## 공통 스킬

세 플로우는 [jarvis-verify](shared/skills/jarvis-verify/SKILL.md)에 **대상 버전, 시나리오, 기대 결과**를 전달한다. 이슈 플로우는 재현 기록에서, 기능 플로우는 명세의 인수 조건에서, 인프라 플로우는 환경별 릴리스 입력과 기대하는 리소스 관계에서 이 입력을 얻는다. 검증은 항목별 실제값, 판정(통과·실패·미실행), 실행 증거를 반환한다. 실패하면 이슈 플로우는 수정을 재개하고 기능 플로우는 해당 구현 작업을 다시 연다.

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
4. 통합 진입점의 선택 표에 새 목적·스킬 이름·설치 옵션을 추가하고, 이 README의 목록에 반영한다.
5. 빈 프로젝트에 `python3 jarvis.py init /path/to/project --flow <이름>`으로 설치해 전용 단계와 공통 스킬을 확인한다.
