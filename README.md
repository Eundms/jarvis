# Jarvis 개발 워크플로

Jarvis는 개발 목적에 따라 독립된 플로우를 제공한다. 각 플로우가 다음 단계와 종료 조건을 결정하고, 공통 스킬은 검증 결과를 호출한 플로우에 돌려준다.

| 목적 | 진입점 | 실행 흐름 |
|---|---|---|
| [이슈 처리](flows/issue/skills/jarvis-issue-workflow/SKILL.md) | `jarvis-issue-workflow` | 발견 → 티켓 작성·분류 → 재현 → 수정 → 검증. 실패하면 수정으로 돌아가고 티켓별 결과를 남긴다. |
| [기능 개발](flows/feature/skills/jarvis-feature-workflow/SKILL.md) | `jarvis-feature-workflow` | Spec Kit 명세 → 계획 → 작업 → 구현. 명세 대비 누락을 보완하고 인수 시나리오를 검증한다. |

## 설치와 호출

Python 3.10 이상에서 Jarvis 저장소의 스크립트를 실행한다. 대상은 기존 프로젝트 디렉터리다.

```sh
python3 jarvis.py init /path/to/project
```

플로우 하나만 설치하려면 끝에 `--flow issue` 또는 `--flow feature`를 붙인다. 선택한 플로우와 공통 스킬을 Codex의 `.agents/skills/`와 Claude Code의 `.claude/skills/`에 설치한다. 나중에 다른 플로우를 추가해도 같은 공통 스킬을 재사용한다.

Codex 호출 예시는 다음과 같다. Claude Code에서는 이름 앞에 `/`를 쓴다.

```text
$jarvis-issue-workflow 공유 일정 수정 후 상대 화면에 이전 시간이 남는 문제를 처리해줘
$jarvis-feature-workflow 공유 일정을 CSV로 내보내는 기능을 만들어줘
$jarvis-verify 이 티켓의 재현 절차를 현재 작업 트리에서 다시 확인해줘
```

설치기는 내용이 같은 파일을 재사용한다. 이전 버전이나 로컬 편집본과 내용이 다르면 충돌 경로를 출력하고 쓰기 전에 중단한다. 업그레이드할 때는 그 경로의 변경을 검토한 뒤 새 버전과 병합하거나 기존 파일을 백업해 옮기고 다시 실행한다.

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

## 공통 스킬

두 플로우는 [jarvis-verify](shared/skills/jarvis-verify/SKILL.md)에 **대상 버전, 시나리오, 기대 결과**를 전달한다. 이슈 플로우는 재현 기록에서, 기능 플로우는 명세의 인수 조건에서 이 입력을 얻는다. 검증은 항목별 실제값, 판정(통과·실패·미실행), 실행 증거를 반환한다. 실패하면 이슈 플로우는 수정을 재개하고 기능 플로우는 해당 구현 작업을 다시 연다.

## 실행 사례 · vvue 푸시 알림

2026-12-04에 `vvue-fe-refactoring` 커밋 `257d989`의 분리 사본에서 Jarvis `80387b6`, Spec Kit CLI 1.4.7, Node v22.23.2로 두 플로우를 실행했다.

| 플로우와 검증 입력 | 변경 전 관찰 | 변경 후 결과 |
|---|---|---|
| 기능 개발 · 명세 A1–A3. 목적지 탭이 열려 있음, 다른 탭만 열려 있음, 열린 탭 없음 | 3월 31일 달력 알림을 눌렀는데 먼저 나열된 3월 30일 탭으로 메시지와 포커스 요청을 보냈다. | 목적지 URL이 일치하는 탭을 우선했다. 대체 탭 사용과 새 창 열기를 포함해 3/3 통과했다. |
| 이슈 처리 · 로컬 티켓 `LOCAL-1`. ID 누락·빈 값 및 유효한 ID로 알림 전송 | ID 없는 서로 다른 두 알림에 같은 `vvue-undefined` 태그가 붙었다. 원본과 기능 구현 직후 버전에서 같은 테스트 2건이 실패했다. | 누락·null·빈 ID에는 태그를 생략했다. 반복 ID와 숫자 0의 기존 처리를 포함해 3/3 통과했다. |

각 플로우는 검증 시점에 같은 `.agents/skills/jarvis-verify/SKILL.md`를 읽었다(당시 SHA-256 앞 12자리 `59f147dd0cf6`). 기능 검증 뒤 이슈 수정이 같은 워커를 변경했으므로 최종 상태에서 두 흐름의 테스트를 함께 실행해 **6/6 통과**를 확인했다.

실제 서비스 워커 소스를 Node VM에 로드하고, 창과 알림 표시 API에는 테스트 대역을 사용했다. 여기서 확인한 범위는 워커가 선택한 URL과 전달한 인수까지다. 실제 브라우저 탭 전환·OS 알림 표시·운영 푸시 발송은 미실행이며, 티켓은 로컬 초안으로 남겼다.

## 새 플로우 추가

1. `flows/<이름>/skills/jarvis-<이름>-workflow/SKILL.md`에 진입점을 만든다. 스킬 폴더명과 frontmatter의 `name`을 일치시키고, 시작 조건·단계별 인계·실패 시 돌아갈 곳·종료 조건을 적는다.
2. 전용 단계는 같은 플로우의 `skills/` 아래에 각각 둔다. 여러 플로우가 같은 입력과 결과를 쓰는 단계는 `shared/skills/`에 한 번 정의하고 스킬 이름으로 호출한다. 모든 스킬 이름은 설치 경로에서 고유해야 한다.
3. 대상 프로젝트에 복사할 기본 설정이 있으면 `flows/<이름>/project/` 아래에 설치될 상대 경로 그대로 둔다. 설치기는 플로우와 스킬을 디렉터리에서 찾는다.
4. 위 목록에 목적과 진입점을 적고, 빈 프로젝트에 `python3 jarvis.py init /path/to/project --flow <이름>`으로 설치해 전용 단계와 공통 스킬을 확인한다.
