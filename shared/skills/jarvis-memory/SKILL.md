---
name: jarvis-memory
description: Jarvis 작업 인계를 저장하고 중단한 작업을 재개한다. 버전 변경을 감지하고 이전 리뷰·QA의 실패 원인과 회귀 검증 방법을 관련 파일로 조회한다.
---

# 작업 저장과 재개

프로젝트 루트에서 [memory.py](../jarvis-workflow/scripts/memory.py)를 실행한다. 아래 예시의 `M`은 설치된 스크립트 경로다. Claude Code에서는 `.claude/skills`를 사용한다. 상태 저장은 조율자가 맡는다.

```sh
M=.agents/skills/jarvis-workflow/scripts/memory.py
python3 -B "$M" list
python3 -B "$M" resume LOCAL-1
python3 -B "$M" recall public/push-notifications.js harness
```

- 명시한 작업 ID나 일치하는 미완료 작업을 찾는다. 여러 후보가 있으면 목표와 범위를 대조한다. 새 작업에는 고유한 ID를 쓴다. 이전 기록에서 외부 작업 권한을 가져오지 않는다.
- `resume`의 `next`에서 이어갈 단계를 확인한다. 이전 인계 내용 `handoff`와 최근 판정 `decision`, `findings`를 실제 파일과 대조한다. `stale: true`이면 HEAD 또는 입력 파일이 변경됐다. 이전 판정 사용을 멈추고 변경 범위와 맥락을 재확인해 새 인계를 저장한다. 미완료 외부 작업은 현재 상태를 조회한 뒤 이어간다.
- `recall`은 지정한 파일 또는 디렉터리와 겹치는 실패만 최신순으로 반환한다. 재현 가능한 회귀 항목을 현재 작업의 필수 조건에 연결한다.

## 단계 인계

작업 시작 및 단계가 바뀔 때 다음 형식의 인계를 임시 파일에 작성한다. `paths`는 프로젝트 상대 **파일** 목록이다. 대상 파일, 관련 계약·테스트, 새 파일과 삭제 파일까지 포함한다. `handoff`에는 완료한 일, 담당 역할, 근거 경로와 다음 행동을 기록한다. 원문 요청·로그나 비밀값은 저장하지 않는다.

```json
{"flow":"issue","mode":"change","goal":"알림 태그 수정","next":"review",
 "paths":["public/push-notifications.js","harness/push-tag.test.cjs"],
 "required":{"A1":"PUSH-1"},"developers":["dev-1"],
 "handoff":"PUSH-1 구현 완료. ID가 누락되는 입력을 검토한다."}
```

```sh
python3 -B "$M" save LOCAL-1 handoff.json --rev 0
python3 -B "$M" review LOCAL-1 review.json --rev 1
python3 -B "$M" qa LOCAL-1 qa.json --rev 2
```

새 작업은 `--rev 0`, 이후에는 **직전 응답의 rev**를 사용한다. 충돌 시 `resume`으로 다른 실행의 결과를 읽는다. 위 명령은 첫 인계가 리뷰이고 재배정 없이 통과한 예다. `save`의 출력이 검증용 작업 입력이다. `attempt`는 리뷰와 QA를 합산해 재배정 시 자동 증가한다.

- `next`는 다음 담당 단계(`planner`, `architect`, `reproduce`, `developer`)나 `blocked`, 요청한 지점까지 끝낸 `stopped`로 저장한다. 검토 전에 필수 조건과 담당 작업 ID를 확정한다.
- 수정본은 `mode: change`, `next: review`, 실제 작성자 ID 목록 `developers`로 저장한다. 리뷰 통과 시 자동으로 `qa`가 열린다. 검증 전용은 `mode: verify`, `next: qa`로 시작한다.
- [리뷰·QA 인계 규격](../jarvis-workflow/references/dispatch.md#qa-인계)으로 받은 보고서를 해당 명령에 전달한다. `reassign`은 실패 담당자에게 인계한다. 수정 후 `save`로 다시 리뷰부터 진행한다. `done`은 검증 통과, `reported`는 검증 전용 미통과다.

기록은 Git 작업 트리별 Git 디렉터리의 `jarvis/state.sqlite3`에 저장한다. Git이 없는 프로젝트에서는 사용자 홈의 `.local/state/jarvis/<프로젝트 경로 해시>/`를 쓴다. 두 클라이언트가 같은 프로젝트 기록을 공유한다.
