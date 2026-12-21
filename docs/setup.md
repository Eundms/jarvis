# 설치와 프로젝트 설정

[Jarvis README](../README.md)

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


## 설치한 스킬 관리

저장소의 `./jarvis`와 `python3 jarvis.py`는 같은 명령을 제공한다. 저장소 경로를 PATH에 추가하면 대상 프로젝트에서 `jarvis doctor`처럼 실행할 수 있다.

```sh
export PATH="$PWD:$PATH"  # Jarvis 저장소 루트에서 실행
cd /path/to/project
jarvis list
jarvis doctor
jarvis update
jarvis update --flow issue
jarvis status
jarvis resume LOCAL-1
```

`init`은 설치할 플로우를 추가한다. `update`는 현재 Jarvis 소스에서 이미 설치된 플로우와 공통 스킬을 갱신한다. 새 릴리스를 적용하려면 Jarvis 저장소부터 갱신한다. 설치 목록에서 사라진 파일은 자동 삭제하지 않는다.

```mermaid
flowchart TD
    A["설치한 플로우 찾기"] --> B{"파일별 내용 비교"}
    B -->|새 버전과 같음| C["재사용"]
    B -->|누락 또는 기존 설치본과 같음| D["복사 대상에 추가"]
    B -->|로컬 수정 또는 출처 불명| E["쓰기 전 중단 · 충돌 경로 표시"]
    C --> F["전체 검사 통과 후 파일과 설치 기록 갱신"]
    D --> F
```

- `.jarvis/installed.json`은 설치본의 SHA-256을 기록한다. 두 클라이언트의 파일과 함께 보존한다. 기록이 없는 이전 버전은 `0cbb737`에서 확인한 원본과 일치하는 변경 대상만 교체한다.
- 충돌 시 표시된 파일을 백업하고 프로젝트의 변경 사항을 검토한다. 원본을 복원하거나 백업한 파일을 설치 경로 밖으로 옮긴 뒤 다시 실행한다. 파일별 교체를 사용하므로 작업 도중 디스크 오류가 나면 `doctor`로 확인하고 다시 실행한다.
- `doctor`는 설정 오류나 파일 누락·로컬 변경 때 실패한다. Git, Spec Kit CLI, Helm, Gitleaks의 PATH 검색 결과는 참고용이다. 외부 서비스 접속이나 권한 검사는 수행하지 않는다.
- `status`는 저장된 작업 목록을, `resume`은 인계 내용과 `stale`을 출력한다. 실제 재개는 클라이언트에서 `$jarvis-workflow LOCAL-1 이어서 진행해줘`처럼 요청한다.

## 티켓 설정

모든 플로우가 프로젝트 루트의 `.jarvis/config.json` 하나를 읽는다. 새 설치는 로컬 초안을 사용한다. 아래에서 한 가지 설정을 선택하고 예시 대상을 실제 프로젝트로 바꾼다.

| 방식 | config.json |
|---|---|
| 로컬 | `{"tracker":"local"}` |
| GitHub Issues | `{"tracker":"github","repository":"owner/repo"}` |
| Jira | `{"tracker":"jira","site_url":"https://team.atlassian.net","project_key":"APP"}` |

`init`과 `update`는 기존 `config.json`을 덮어쓰지 않는다. 이전 `.jarvis/jira.json`은 보존되며 자동으로 활성화되지 않는다. 기존 Jira 연동을 계속 쓸 경우 [VVUE 예시](../examples/vvue.json)를 참고해 대상을 확인한 후 새 설정에 옮긴다.

외부 티켓은 사용자가 허용한 범위에서 조율자가 연결된 도구로 처리한다. CLI 자체는 티켓을 발행하지 않는다. [공통 Jira 작업 절차](../shared/skills/jarvis-workflow/references/jira.md) · [이슈 작성 예시](../flows/issue/examples/couple-calendar.md)

## Jira 커밋 검사

Jarvis 저장소 자체에는 JAR 프로젝트가 설정돼 있다. 다른 프로젝트는 [티켓 설정](#티켓-설정)에서 `tracker`를 `jira`로 지정한다. `install-hooks`가 해당 사이트와 프로젝트 키를 로컬에 고정하므로 설치 전에 두 값을 확인한다. `local`과 `github`로 처음 설치하면 기존 Gitleaks 검사만 적용된다.

### Jira 조회 인증

Git 훅은 조율자의 Jira 세션과 별도로 티켓을 조회한다. 다음 중 한 가지를 준비한다.

- **[Jira Cloud REST API 기본 인증](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/)**을 사용하려면 `https://<사이트>.atlassian.net`에서 사용할 수 있는 계정과 API 토큰을 준비한다. 비밀값 관리 도구로 Git을 실행하는 환경에 `JARVIS_JIRA_EMAIL`과 `JARVIS_JIRA_API_TOKEN`을 제공한다. 해당 계정에 Task, 스토리와 에픽을 읽을 권한이 필요하다. 인증값을 설정 파일이나 커밋에 넣지 않는다.
- **외부 조회 프로그램**을 사용하려면 설치 명령에 `--jira-reader /absolute/path/to/reader`를 추가한다. 대상 저장소 바깥에 있는 신뢰할 수 있는 실행 파일의 절대 경로만 지정한다. 프로그램은 순서대로 사이트 URL과 Task 키를 인수로 받아 매번 Jira에서 현재 상태를 조회한다. 실패하면 0이 아닌 종료 코드를 반환한다. 성공하면 표준 출력의 JSON 객체에 `issues` 배열을 담아 Task, 연결된 스토리와 에픽을 반환한다. [응답 예시](../tests/test_ticket_hooks.py)의 `issues()`처럼 각 객체에 `key`와 `fields`를 넣고 프로젝트·유형·상태와 해당하는 `parent`, `issuelinks`, `subtasks`를 포함한다.

같은 프로젝트에 훅을 재설치하면 기존 조회 프로그램을 유지한다. 프로그램을 바꾸려면 `--jira-reader`에 새 경로를 지정한다. 기본 인증으로 돌아가려면 `--jira-rest`를 붙여 재설치한다.

### 설치와 사용

1. Jarvis 저장소 루트에서 `./jarvis install-hooks .`을 실행한다. 다른 프로젝트라면 `.` 자리에 해당 Git 루트 경로를 넣는다. 기존 Jarvis Gitleaks 훅만 설치돼 있다면 같은 명령으로 갱신한다. [Gitleaks 설치와 규칙 지정](#로컬-gitleaks-커밋푸시-훅)을 참고한다.
2. [유즈케이스별 티켓 구성 예시](../README.md#jira에서-사용자-요구와-커밋을-연결하는-방법)에 따라 변경할 기능의 스토리와 담당 Task를 찾는다. 해당 Task를 **진행 중**으로 전환하고 작업한다.
3. 변경 파일을 Task별로 검토하고 스테이징한 뒤 대상 프로젝트에서 `git commit -m "[APP-42] 추억 편집 권한 검사 통일"`처럼 제목을 지정한다. `APP-42`는 담당 Task 키로 바꾼다. [Git 훅](https://git-scm.com/docs/githooks) 중 편집기 실행 전의 `prepare-commit-msg`와 메시지 확정 시점의 `commit-msg`에서 제목과 티켓을 검사한다. 제목을 비워 두면 편집기가 열리기 전에 차단된다.
4. 검증 후 승인된 범위에서 푸시한다. `pre-push`는 전송 범위의 중간 커밋도 확인한다. 푸시에 성공한 뒤 관련 Task에 커밋과 검증 결과를 기록하고 완료 처리한다.

### 검사가 차단된 경우

| 확인할 항목 | 해결 방법 |
|---|---|
| 제목과 키 | 제목 첫머리에 대괄호로 감싼 해당 프로젝트의 Task 키 하나와 공백, 변경 설명을 쓴다. 에픽·스토리·Subtask 키는 사용할 수 없다. |
| 유형과 상태 | 이슈 유형은 `Task` 또는 `작업`이어야 한다. 진행 중 상태 범주에서 상태 이름이 `진행 중` 또는 `In Progress`인지 확인한다. |
| 관계 | Task 아래 Subtask가 하나 이상 있어야 한다. Task는 `Relates`로 스토리 한 개와 연결하고, 두 티켓의 부모를 같은 에픽으로 지정한다. 스토리와 에픽은 모두 열려 있어야 한다. |
| 인증과 통신 | Git을 실행한 환경의 인증 정보, 사이트, 조회 권한과 네트워크를 확인한다. 오프라인이거나 응답을 확인할 수 없으면 검사를 통과할 수 없다. |
| 앞선 커밋 | 푸시 범위에 포함된 이전 커밋의 제목과 Task 상태도 확인한다. 공개된 이력을 임의로 고치지 않는다. |

훅은 설치한 체크아웃에만 적용된다. 새 클론과 다른 워크트리에서도 설치를 확인한다. 로컬 설정을 바꿀 수 있는 사용자는 훅을 비활성화할 수 있다. 모든 경로에서 적용해야 하는 정책은 원격 저장소에서도 별도로 검사한다.

## 기능 개발 설정

대상 프로젝트에 GitHub Spec Kit의 에이전트 통합이 필요하다. 새 Codex 프로젝트는 아래처럼 준비한다.

```sh
uv tool install specify-cli
specify init my-project --integration codex --integration-options=--skills
python3 jarvis.py init my-project --flow feature
```

Claude Code는 두 번째 줄에 `specify init my-project --integration claude`를 사용한다. 기존 프로젝트에 도입할 때는 초기화가 관리 파일을 변경할 수 있으므로 공식 도입 절차를 따른다. Superpowers가 설치된 환경에서는 원인이 불명확한 테스트 실패를 조사할 때 해당 디버깅 스킬을 활용한다. [Spec Kit 가이드](https://github.github.io/spec-kit/how-to/existing-projects.html) · [Superpowers](https://github.com/obra/superpowers)

## 인프라 설정

`python3 jarvis.py init /path/to/k8s-gitops --flow infra`로 설치한다. `kubernetes-operations`의 GitOps·Helm·매니페스트·보안 정책 스킬 네 개와 각 참고 파일을 검증한 커밋으로 고정해 함께 배포한다. Jarvis는 작업에 해당하는 스킬을 선택하고 환경별 검증을 `jarvis-verify`에 넘긴다. 검증 시점에는 클러스터 연결이나 GitOps 푸시 없이 로컬 선언과 렌더링 결과를 사용한다. [업스트림 e66c24f](https://github.com/wshobson/agents/tree/e66c24f24d475dff3d34cc3042038b4003ced44e/plugins/kubernetes-operations) · [MIT 라이선스](../flows/infra/project/.jarvis/licenses/kubernetes-operations.txt)

## 유지보수

[코드 분석](../shared/skills/jarvis-code-analysis/SKILL.md)과 [기존 동작 기록](../shared/skills/jarvis-characterize/SKILL.md)을 먼저 수행한다. 리팩터링은 [변경 계획](../shared/skills/jarvis-refactor-plan/SKILL.md)에 따라 [함수·컴포넌트 추출, 중복 제거, 분기 단순화](../shared/skills/jarvis-refactor/SKILL.md) 중 필요한 단계만 실행한다.

성능 개선은 [기준 측정](../shared/skills/jarvis-benchmark/SKILL.md) → [병목 개선](../shared/skills/jarvis-optimize/SKILL.md) → 동일 조건 재측정 순서다. 조율자는 최초 값과 조건을 저장하고 재작업에서도 유지한다. 측정값이 없거나 비교 조건이 다르면 통과하지 않는다. 운영 중인 장애의 원인 파악만 요청하면 읽기 전용 운영 진단을 사용한다.

격리된 Python 예제에서 위 R1과 P1을 한 백엔드 담당자에게 배정했다. R1은 두 공개 함수의 배송비 계산을 공통 함수로 옮긴 뒤 금액 5,002개에서 원래 결과와 대조했다. P1은 상품 ID 세 종류가 반복되는 입력 60개에서 저장소 조회가 60회에서 3회로 줄었다. 누락값과 순서, 요청 간 캐시 분리를 포함해 독립 리뷰와 QA가 각 5건을 통과했다. 이 수치는 예제의 호출 횟수이며 실제 서비스 응답 시간은 측정하지 않았다.

## 디자인과 구현 인계

[디자인 전용 플로우](../flows/design/skills/jarvis-design-workflow/SKILL.md)는 제품 코드 변경 없이 요청한 시안이나 명세까지 작성한다. 기존 공용 컴포넌트·팔레트를 확인하고 상태별 문구와 행동, 모바일·데스크톱 배치, 키보드 이동과 포커스를 정리한다. 설계만 검토했다면 실제 렌더링 확인 여부를 구분해 보고한다.

구현까지 요청하면 기존 기능·이슈 플로우에서 [공통 디자인 스킬](../shared/skills/jarvis-ui-design/SKILL.md)을 사용한다. `D1: design`은 디자이너, `F1: ui`는 프론트 담당이다. 시안 자체의 누락은 디자이너에게, 시안과 다른 구현은 프론트에, 기술 계약 문제는 아키텍트에게 돌아간다.

## 운영 진단 설정

`python3 jarvis.py init /path/to/project --flow sre`로 진단만 설치할 수 있다. 시간대와 대상 환경이 명시된 비식별 관측 자료를 준비한다. [영향 확인](../flows/sre/skills/jarvis-sre-triage/SKILL.md) → [원인 분석](../flows/sre/skills/jarvis-sre-diagnose/SKILL.md) → 독립 QA → [결과 인계](../flows/sre/skills/jarvis-sre-report/SKILL.md) 순서다.

운영 진단은 요청할 때 실행하며 `verify`로만 저장된다. 운영 SQL 실행, 재시작, 배포, 알림 발송, Jira 변경은 수행하지 않는다. QA는 진단 참여자와 분리한다. 후속 관측 자료가 없으면 회복 여부는 미확인으로 남긴다. 기존 진단을 다시 열면 `diagnosis`에서 진단 요약, `verified`와 `findings`에서 통과 근거와 남은 문제를 볼 수 있다. 로컬 수정 요청은 새 작업으로 분리한다.

## 프로젝트 README 작성과 업데이트

문서화만 설치할 때는 `python3 jarvis.py init /path/to/project --flow docs`를 실행한다. 전체 설치에는 문서화도 포함된다.

```text
$jarvis-workflow 이 프로젝트 README를 새로 작성해줘. 처음 실행하는 방법과 테스트 방법을 포함해줘.
$jarvis-workflow 이번 CLI 변경에 맞춰 tools/README.md의 예시만 갱신해줘.
$jarvis-workflow README의 설명과 코드가 다른 부분만 찾아줘. 파일은 수정하지 마.
```

[공통 README 스킬](../shared/skills/jarvis-readme/SKILL.md)은 현재 코드와 설정에서 명령과 옵션을 확인한다. 기존 문서의 편집 내용과 관련 없는 절은 보존한다. 검토만 요청하면 불일치와 근거를 보고한다.

기능·이슈·인프라 작업에서 설치법이나 환경 변수, 공개 API, 실행 방법이 바뀌면 문서화 담당자가 영향을 확인한다. 문서 변경이 필요하고 요청 범위에 포함되면 원래 플로우에 문서 작업을 추가한다. 이 경우 `--flow docs`를 따로 설치할 필요가 없다. QA에서 예시만 실패하면 해당 README를 쓴 담당자에게 돌아간다. [문서 작업 배정 기준](../shared/skills/jarvis-workflow/references/dispatch.md#문서-작업)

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
- **탐지 규칙**은 `.githooks/gitleaks.toml`, `.gitleaks.toml`, 명시한 `--config`를 각각 적용한다. 프로젝트 규칙이 하나도 없으면 Gitleaks 기본 규칙과 기존 VVUE 규칙 3개가 포함된 [번들 설정](../jarvis_gitleaks/gitleaks.toml)을 사용한다. 설치할 때 있던 규칙 파일이 사라지거나 스캐너를 실행할 수 없으면 차단한다. 탐지 시 커밋·파일·줄·규칙 ID를 표시하고 비밀값은 숨긴다.

설치 파일과 설정은 해당 체크아웃의 Git 메타데이터에만 저장된다. 기존 훅과 설정 파일은 원래 위치에 보존되며, 이미 활성화된 다른 훅도 이어서 사용한다. Jarvis 검사 자체는 Docker를 사용하지 않는다. 기존 훅이 Docker 등 별도 도구를 호출하는 경우 그 훅의 의존성은 계속 적용된다. 같은 명령을 재실행해도 훅이 중복 연결되지 않는다.

기존 작업과 원격을 건드리지 않고 검사기를 검증하려면 Jarvis 저장소에서 다음 테스트를 실행한다. 테스트는 임시 복제본을 만들고 실제 훅에 Git의 ref 입력을 전달한다. `GITLEAKS_BIN`은 실행 파일이 PATH에 있으면 생략할 수 있다.

```sh
GITLEAKS_BIN=/path/to/gitleaks python3 -m unittest discover -s tests -p 'test_gitleaks_hooks.py' -v
```

vvue 프론트·백엔드·k8s-gitops의 새 로컬 복제본에서도 스테이징된 테스트용 비밀값과 후속 커밋에서 삭제된 비밀값을 각각 차단했다. 이 검증에서는 원격에 푸시하지 않았다.
