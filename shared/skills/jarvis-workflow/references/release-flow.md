# 정책을 적용한 개발과 출시

## 개발과 통합

각 소스 저장소 루트에서 실행한다. 훅은 기존 Gitleaks 검사 및 Jira Task 확인을 유지한다. GitOps와 CI 저장소의 자동화 전용 경로는 별도로 관리한다.

```sh
B=.agents/skills/jarvis-workflow/scripts/branches.py
python3 -B "$B" start feature/KAN-123-login ../login-web
python3 -B "$B" pr feature/KAN-123-login develop
```

- 개발과 일반 수정은 최신 원격 develop에서 feature 또는 bugfix로 분기한다. 커밋 제목은 `[KAN-123] 설명`으로 시작한다. 구현 후 개발자 단위·통합 테스트, 독립 리뷰와 PR 회귀 검사를 거쳐 develop에 병합한다.
- 출시할 범위를 Jira Fix Version 및 직전 태그 이후 변경 내역과 맞춘다. 미포함 기능이 남아 있으면 분기를 보류한다. 두 앱에서 각각 `start release/1.3.0 ../rc-1.3.0`을 실행하고 해당 worktree에서 `git push -u origin release/1.3.0`으로 최초 공개한다. 안정화 중에는 `start release-fix/KAN-124-login ../fix --base release/1.3.0`으로 결함만 수정하고 해당 release로 PR을 연다.
- 긴급 수정은 실제 운영 이력의 태그를 확인하고 `start hotfix/KAN-125-login ../urgent --deployed v1.2.0`으로 분기한다. master와 라이브 태그가 다르면 중단하고 차이를 조사한다. 장애 재현 및 회귀 근거를 남긴다. 진행 중인 Staging QA를 덮어쓰지 않는다. 기존 후보의 취소 또는 실패와 환경 복구를 확인한 후 긴급 후보로 전환한다.

## 후보 확정과 QA

워크스페이스 루트에서 실행한다. 아래 변수는 CI가 확인한 전체 sha256 다이제스트다. GitOps 기준은 원격 master로 고정한다. 각 이미지의 소스 라벨이 실제 분기 SHA와 일치하는지 CI에서 확인한다.

```sh
S=.agents/skills/jarvis-workflow/scripts
python3 -B "$S/release_ops.py" candidate 1.3.0 1 --image "web=$WEB" --image "api=$API"
```

API만 긴급 수정할 때는 패치 버전과 `--hotfix api=hotfix/KAN-125-login`을 사용한다. 웹은 운영 중인 SHA와 다이제스트를 유지한다. 후보 출력 전체를 [릴리즈 사전 검증](../../jarvis-release/SKILL.md)의 candidate에 전달한다. 릴리즈 노트, 영향, 복구 계획과 CI를 확인하고 후보별로 새 작업 ID를 사용한다.

1. [배포 계획 및 이벤트](../../jarvis-deployment/SKILL.md)를 staging, seoul 순으로 기록한다. 릴리즈 사전 검토가 끝나면 staging에서 approve → begin → verify를 수행한다. verify는 배포 상태 확인이며 결과는 awaiting_qa다.
2. 독립 QA 담당자가 실제 Staging에서 인수 및 회귀 시나리오를 실행한다. `deployment.py record REL-130 qa.json --rev 4`와 같이 현재 rev를 사용한다. 이벤트의 공통 필드 version, environment, actor, evidence 외에 action은 qa-pass, candidate는 실측한 전체 후보, acceptance와 regression은 각각 테스트 결과 링크다. 개발·배포 담당자의 자체 확인은 인정하지 않는다.
3. 실패하면 fail과 결함 티켓을 기록하고 운영 승격을 취소한다. 복구 후 수정본은 새 작업 ID와 증가한 RC 번호로 다시 시작한다. 브랜치가 이동하거나 운영 핫픽스가 선행한 경우에도 동일하다.
4. 운영 승인 근거를 seoul의 approve로 기록한다. `release_ops.py publish-qa REL-130`으로 대상 SHA를 확인하고 게시 권한이 있으면 `--execute`로 동일 커밋에 GitHub 상태를 게시한다. 그 후 release 또는 hotfix에서 master로 PR을 연다. 상태 게시 전에 열린 PR은 정책 검사를 재실행한다.
5. 병합 결과 트리가 후보와 일치해야 운영 begin을 허용한다. 검증된 이미지 두 개를 digest로 복사하고 원본과 대조한다. 재빌드 금지. 배포 확인과 서비스 스모크 테스트가 통과한 뒤 verify를 기록한다. 실패 시 기존 승인 및 롤백 절차를 따른다.
6. 운영 반영을 확인한 master SHA에 버전 태그를 한 번만 생성하고 GitHub Release와 Jira 버전을 게시한다. master → develop PR과 진행 중인 release에 대한 핫픽스 역병합을 확인한다. 새 후보로 재검증한다. 태그와 외부 출시는 승인된 릴리즈 담당 경로를 사용한다.

상태 게시와 실제 배포는 별개다. GitHub 쓰기 권한과 승인 증빙을 관리하는 CI 계정을 제한한다. Jarvis 로컬 기록은 외부 승인자 신원을 인증하지 않는다.
