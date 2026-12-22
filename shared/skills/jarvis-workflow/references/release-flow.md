# 정책을 적용한 개발과 출시

## 개발과 통합

각 소스 저장소 루트에서 실행한다. 훅은 기존 Gitleaks 검사 및 Jira Task 확인을 유지한다. GitOps와 CI 저장소의 자동화 전용 경로는 별도로 관리한다.

```sh
B=.agents/skills/jarvis-workflow/scripts/branches.py
python3 -B "$B" start feature/KAN-123-login ../login-web
python3 -B "$B" pr feature/KAN-123-login develop
```

- 개발과 일반 수정은 최신 원격 develop에서 feature 또는 bugfix로 분기한다. 커밋 제목은 `[KAN-123] 설명`으로 시작한다. 구현 후 개발자 단위·통합 테스트, 독립 리뷰와 PR 회귀 검사를 거쳐 develop에 병합한다.
- 안정화 중 발견된 결함은 변경 대상 저장소에서 `start release-fix/KAN-124-login ../fix --base release/1.3.0`으로 분기하고 해당 release로만 PR을 연다.
- 긴급 수정은 실제 운영 태그에서 `start hotfix/KAN-125-login ../urgent --deployed v1.2.0`으로 시작한다. 운영과 master가 다르면 분기를 중단하고 이력을 먼저 대조한다.

## 프로젝트별 QA 선택

워크스페이스의 `.jarvis/policy.json`에서 `environments`에 서로 다른 QA 환경명과 운영 환경명을 순서대로 적는다. 각 프로젝트에 맞는 검증 방식을 `qa`에 지정한다.

| 환경 순서 예시 | qa 설정 | 확인 방법 |
| --- | --- | --- |
| `["ci","seoul"]` | `{"provider":"github-actions","workflow":".github/workflows/jarvis.yml","job":"Jarvis regression"}` | 변경한 저장소마다 PR 소스 SHA·브랜치·워크플로와 최신 성공 실행을 대조한다. |
| `["staging","prod"]` | `{"provider":"gitops"}` | 고정 GitOps 커밋의 apps/environments/staging/values.yaml에서 도메인과 저장소를 확인한다. |
| `["lab","prod"]` | `{"provider":"external"}` | 별도 환경에서 담당자가 수집한 실측 후보와 인수·회귀 근거를 기록한다. 외부 시스템을 자동 조회하지 않는다. |

미지정 시 gitops를 사용한다. QA 환경이나 정책을 바꾸면 기존 승인은 유효하지 않다. 실행 중인 이전 계획은 실패·취소 또는 복구 후 새 RC로 진행한다. CI 검사는 실제 사용자 인수 확인이나 이미지의 출처 검증을 대체하지 않는다.

## 범위 확인과 분기

워크스페이스 루트에서 아래 명령을 실행한다. 외부 쓰기 명령은 대상과 권한을 확인한 뒤에만 `--execute`를 붙인다.

```sh
S=.agents/skills/jarvis-workflow/scripts
R=$S/release_ops.py
python3 -B "$R" plan 1.3.0
python3 -B "$R" cut 1.3.0 --execute
python3 -B "$R" candidate 1.3.0 1 --image "web=$WEB"
```

1. plan은 기존 release가 있으면 해당 SHA를 사용한다. 신규 분기에는 develop을 사용한다. master와 파일 트리가 동일한 저장소는 제외한다. 변경된 저장소의 누락된 브랜치만 cut으로 생성한다. 운영 기능이 빠졌거나 변경 대상이 없으면 중단한다. 배포 전까지 대상 브랜치를 유지한다.
2. 운영 이력과 master가 다를 수 있는 VVUE는 Jenkins의 검증된 seoul-release.json에서 build, rolloutVerified, target, sources, targetImages를 워크스페이스 `.jarvis/seoul-release.json`에 보관한다. target은 운영 배포에 사용한 GitOps 커밋이다. 다음 출시 전에 최신 성공 기록으로 갱신한다. 실제 운영 이미지와 GitOps가 다르면 진행하지 않는다.
3. 위 후보 예시는 웹만 변경했다. API도 바뀌면 `--image "api=$API"`를 추가한다. API 긴급 수정만 있다면 `--hotfix api=hotfix/KAN-125-login --image "api=$API"`를 사용한다. 실제 CI가 확인한 sha256 다이제스트를 사용한다. 미변경 서비스는 운영 이미지와 소스 기준을 고정한다. 해당 서비스의 빌드·분기·승격·태그는 생략한다.
4. 후보 JSON 전체를 [릴리즈 사전 검증](../../jarvis-release/SKILL.md)에 전달한다. 추출한 tickets를 실제 포함 PR과 대조한다. 배포 계획 등록 후 `python3 -B "$R" jira REL-130`으로 변경 계획을 확인한다. 승인 후 실행하면 기존 Fix Version을 보존하며 새 버전을 추가한다. Jira REST 실행에는 등록된 프로젝트와 JARVIS_JIRA_EMAIL, JARVIS_JIRA_API_TOKEN이 필요하다.

## QA와 운영 승격

GitHub Actions를 사용하는 프로젝트는 분기 후 `python3 -B "$R" check-qa 1.3.0`으로 커밋별 회귀 검사 링크와 차단 사유를 조회할 수 있다. 이 조회는 승인을 기록하지 않는다.

1. [배포 계획과 이벤트](../../jarvis-deployment/SKILL.md)의 이름에 프로젝트의 환경 순서를 적용한다. 첫 환경에서 approve → begin → verify를 기록한다. CI인 경우 격리된 CI 실행과 검증 결과를 기록하고 GitOps 이미지 복사를 실행하지 않는다. verify의 결과는 awaiting_qa다.
2. 인수 및 회귀 검증을 마친 독립 담당자의 판정은 `python3 -B "$S/deployment.py" record REL-130 qa.json --rev 4`처럼 현재 rev로 기록한다. 공통 필드 version, environment, actor, evidence 외에 action은 qa-pass, candidate는 실측한 전체 후보, acceptance와 regression은 각각 검증 근거다. 실패 시 fail과 결함을 기록하고 수정 후 새 RC와 작업 ID로 재검증한다.
3. 운영 approve 기록 후 `python3 -B "$R" publish-qa REL-130`으로 대상을 확인한다. 승인된 게시에만 `--execute`를 사용한다. 기존 GitHub 필수 상태 이름은 호환성을 위해 Jarvis/staging-qa로 유지한다. 설명에 실제 환경과 RC가 표시된다. 미리 열어 둔 PR은 실패한 정책 검사만 다시 실행한다.
4. 변경한 저장소의 master 병합 결과와 후보 트리가 일치해야 운영 begin을 허용한다. 승인한 이미지만 승격하고 운영 GitOps와 실제 환경을 대조한 후 verify를 기록한다. 실패 시 승인된 롤백을 따른다.

## 출시 종료

- `python3 -B "$R" finish REL-130`으로 대상 태그와 역병합 경로를 확인한다. 운영 확인 후 승인된 실행에만 `--execute`를 붙인다. 운영 커밋에 태그와 GitHub Release를 만들며 기존 태그를 이동하지 않는다. 미반영 수정은 develop, 핫픽스는 진행 중인 릴리즈까지 역병합 PR을 연다. PR 검사를 통과해야 병합할 수 있다.
- `python3 -B "$R" jira REL-130 --release --execute`는 완료된 이슈와 버전 범위가 일치해야 출시 처리한다. 버전 연결과 출시 승인은 별개다.
- 역병합 완료 후 삭제까지 허용된 경우에만 finish에 `--execute --cleanup`을 사용한다. 대상 SHA가 변경됐거나 보호 규칙이나 훅이 차단하면 보존한다. VVUE의 삭제 금지 규칙은 유지한다.
