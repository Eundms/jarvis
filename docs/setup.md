# 설치와 프로젝트 설정

[Jarvis README](../README.md)

## 설치와 호출

Python 3.10 이상에서 Jarvis 저장소의 스크립트를 실행한다. 대상은 기존 프로젝트 디렉터리다.

```sh
python3 jarvis.py init /path/to/project
```

플로우 하나만 설치하려면 끝에 `--flow issue`, `--flow feature`, `--flow infra` 중 하나를 붙인다. 선택한 플로우와 통합 진입점, 맥락·작업 기록·리뷰·검증 스킬을 Codex의 `.agents/skills/`와 Claude Code의 `.claude/skills/`에 설치한다. 부분 설치에서도 통합 진입점을 쓸 수 있다. 요청에 맞는 플로우가 빠져 있으면 해당 설치 옵션을 안내한다.

같은 진입점에 목적과 종료 지점을 적는다.

```text
$jarvis-workflow 일정 수정 후 상대 화면에 이전 시간이 남아. 재현까지만 해줘.
$jarvis-workflow 공유 일정을 CSV로 내보내고 싶어. 명세까지만 만들어줘.
$jarvis-workflow 앱 차트의 환경별 values와 Service 연결을 배포 없이 확인해줘.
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

`init`과 `update`는 기존 `config.json`을 덮어쓰지 않는다. 이전 `.jarvis/jira.json`은 보존되며 자동으로 활성화되지 않는다. 기존 Jira 연동을 계속 쓸 경우 [VVUE 예시](../examples/vvue.json)를 참고해 대상을 확인한 후 새 설정에 옮긴다. 인증 정보는 연결된 도구에서 관리한다.

외부 티켓은 사용자가 허용한 범위에서 조율자가 연결된 도구로 처리한다. CLI 자체는 티켓을 발행하지 않는다. [Jira 연동](../flows/issue/skills/jarvis-issue-workflow/references/jira.md) · [이슈 작성 예시](../flows/issue/examples/couple-calendar.md)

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
