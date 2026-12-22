---
name: jarvis-memory
description: Jarvis 작업 인계를 저장하고 중단한 작업을 재개한다. 버전 변경을 감지하고 이전 리뷰·QA의 실패 원인과 회귀 검증 방법을 관련 파일로 조회한다.
---

# 작업 저장과 재개

워크스페이스에서는 상위와 연결된 모든 저장소가 상위 `.jarvis/state.sqlite3`을 사용한다. 같은 ID, 버전 및 `rev`로 이어간다. 상위에서 `paths`는 `web/src/view.ts`처럼 등록한 **실제 폴더명**을 포함한다. 멤버에서는 자기 파일의 상대경로도 가능하다. 인계에는 항상 응답에 담긴 전체 경로를 사용한다. 입력 JSON 파일은 명령을 실행한 폴더 기준이다.

기존 저장소의 연결 전 기록은 `list`에 `폴더명:기존ID`로 표시된다. `legacy: true`인 기록은 조회만 가능하다. 과거 승인이나 배포 이력을 새 공유 작업에 복사하지 않는다. 후속 작업은 새 ID로 만들고, 기존 ID와 근거를 인계에 남긴다. 동시에 갱신되어 `rev`가 맞지 않으면 `resume`한 뒤 변경을 대조한다.

프로젝트 루트에서 [memory.py](../jarvis-workflow/scripts/memory.py)를 실행한다. 아래 예시의 `M`은 설치된 스크립트 경로다. Claude Code에서는 `.claude/skills`를 사용한다. 상태 저장은 조율자가 맡는다.

```sh
M=.agents/skills/jarvis-workflow/scripts/memory.py
python3 -B "$M" list
python3 -B "$M" resume LOCAL-1
python3 -B "$M" recall public/push-notifications.js harness
python3 -B "$M" plan request.json
python3 -B "$M" brief LOCAL-1 PUSH-1
```

- 명시한 작업 ID나 일치하는 미완료 작업을 찾는다. 여러 후보가 있으면 목표와 범위를 대조한다. 새 작업에는 고유한 ID를 쓴다. 이전 기록에서 외부 작업 권한을 가져오지 않는다.
- `resume`의 `next`에서 이어갈 단계를 확인한다. 이전 인계 내용 `handoff`와 최근 판정 `decision`, `findings`를 실제 파일과 대조한다. `stale: true`이면 HEAD 또는 입력 파일이 변경됐다. 이전 판정 사용을 멈추고 변경 범위와 맥락을 재확인해 새 인계를 저장한다. 미완료 외부 작업은 현재 상태를 조회한 뒤 이어간다.
- `recall`은 지정한 파일 또는 디렉터리와 겹치는 실패만 최신순으로 반환한다. 재현 가능한 회귀 항목을 현재 작업의 필수 조건에 연결한다.

`plan`은 [등급과 직군 미리보기](../jarvis-workflow/references/adaptive.md)다. 실제 인계 때도 같은 입력으로 분류한다. `brief`는 저장된 작업에서 담당 작업 ID 하나의 조건과 근거를 추린다. 재배정 시 담당자에게 해당 결과와 수정 경로를 주고, 리뷰·QA에는 `resume` 전체 결과를 전달한다.

## 단계 인계

화면·기능을 변경할 때 [기획·디자인 기준](../jarvis-workflow/references/standards.md#구현과-검증)을 `bindings`로 연결한다. 적용한 원문과 해시는 `standards`에 저장되고 검증 대상과 필수 조건에 포함된다.

작업 시작 및 단계가 바뀔 때 다음 형식의 인계를 임시 파일에 작성한다. `paths`는 프로젝트 상대 **파일** 목록이다. 대상 파일, 관련 계약·테스트, 새 파일과 삭제 파일까지 포함한다. `handoff`에는 완료한 일, 담당 역할, 근거 경로와 다음 행동을 기록한다. 원문 요청·로그나 비밀값은 저장하지 않는다.

```json
{"flow":"issue","mode":"change","goal":"알림 태그 수정","next":"review",
 "paths":["public/push-notifications.js","harness/push-tag.test.cjs"],
 "work":{"PUSH-1":"web"},"required":{"A1":"PUSH-1"},"assignees":{"PUSH-1":"dev-1"},
 "handoff":"PUSH-1 구현 완료. ID가 누락되는 입력을 검토한다."}
```

```sh
python3 -B "$M" save LOCAL-1 handoff.json --rev 0
python3 -B "$M" review LOCAL-1 review.json --rev 1
python3 -B "$M" qa LOCAL-1 qa.json --rev 2
```

새 작업은 `--rev 0`, 이후에는 **직전 응답의 rev**를 사용한다. 충돌 시 `resume`으로 다른 실행의 결과를 읽는다. 위 명령은 첫 인계가 리뷰이고 재배정 없이 통과한 예다. `save`의 출력이 검증용 작업 입력이다. `attempt`는 리뷰와 QA를 합산해 재배정 시 자동 증가한다.

- `next`는 다음 담당 단계(`planner`, `architect`, `reproduce`, `diagnose`, `consult`, `baseline`, `design`, `developer`, `document`)나 `blocked`, 요청한 지점까지 끝낸 `stopped`로 저장한다. 검토 전에 필수 조건과 담당 작업 ID를 확정한다.
- [업무별 인계](../jarvis-workflow/references/activities.md)에서 `activities`와 `baselines`를 확인한다. 리팩터링·부채·성능은 변경 전 `baseline`을 저장하고 디자인 산출물 작성은 `design`으로 시작한다. 저장 응답의 `skills`, 자동 조건을 포함한 `required`와 기준값을 전달한다. 재시도 때도 최초 기준을 쓴다. QA 후 `verified`, `findings`와 성능 통과 수치 `measurements`를 확인한다.
- [문서 작업](../jarvis-workflow/references/dispatch.md#문서-작업)은 `work`에 `"DOC-1":"readme"`처럼 지정한다. 작성·갱신은 `next: document`, 읽기 전용 검토는 `next: consult`다. 리뷰·QA 전에 각 문서 작업 ID에 필수 조건을 연결한다. 문서 작업을 포함한 QA 결과는 `resume`의 `verified`에 통과 근거를, `findings`에 미통과 근거를 남긴다.
- 작업을 나누는 즉시 [직군 배정표](../jarvis-workflow/references/dispatch.md#직군-배정)에 따라 `work`와 필요시 `signals`를 지정한다. 이후 생략하면 저장된 배정을 재사용한다. `required`는 매번 기존 ID 연결을 유지한다. 응답에서 `team`, `owners`를 확인한다.
- 실제 호출 후 `assignees`에 작업 ID별 담당 에이전트 ID를 기록한다. 담당자가 바뀌면 해당 항목만 갱신한다. 이전 담당자까지 변경 모드에서는 `developers`, 검증 전용에서는 `analysts`에 자동 포함된다. 추가 작성자·진단자는 각 목록에 따로 기록한다.
- `flow: sre`는 항상 `mode: verify`다. `next: diagnose`로 시작하고 `next: qa` 전에 `analysts`에 진단 참여자의 실제 ID를 기록한다. 진단 참여자는 같은 작업의 QA를 맡을 수 없다. QA에 전달할 `handoff`에는 익명화한 진단 요약과 한계를 적는다. 종료 후 `resume`에서 이 요약은 `diagnosis`, 통과 근거는 `verified`, 미통과 근거는 `findings`로 확인한다.
- 수정본은 `mode: change`, `next: review`, 실제 작성자 ID 목록 `developers`로 저장한다. 리뷰 통과 시 자동으로 `qa`가 열린다. 검증 전용은 `mode: verify`, `next: qa`로 시작한다.
- [리뷰·QA 인계 규격](../jarvis-workflow/references/dispatch.md#qa-인계)으로 받은 보고서를 해당 명령에 전달한다. `reassign`은 실패 담당자에게 인계한다. 수정 후 `save`로 다시 리뷰부터 진행한다. `done`은 검증 통과, `reported`는 검증 전용 미통과다.

기록은 Git 작업 트리별 Git 디렉터리의 `jarvis/state.sqlite3`에 저장한다. Git이 없는 프로젝트에서는 사용자 홈의 `.local/state/jarvis/<프로젝트 경로 해시>/`를 쓴다. 두 클라이언트가 같은 프로젝트 기록을 공유한다.
