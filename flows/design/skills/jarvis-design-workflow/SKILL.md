---
name: jarvis-design-workflow
description: 제품 구현 없이 화면 디자인, UX 흐름, 상태별 시안과 개발 인계용 명세를 작성하거나 검토한다.
---

# 디자인 플로우

직접 호출할 때는 [통합 진입점](../jarvis-workflow/SKILL.md)의 위임과 기록 절차를 적용한다. 위임받은 에이전트는 맡은 단계만 실행한다.

변경 작업은 조율자가 [프로젝트 티켓 설정](../jarvis-workflow/SKILL.md#프로젝트-티켓-설정)을 확인하고 작업 ID와 티켓을 연결한 뒤 시작한다.

1. 조율자가 대상 화면과 요청한 산출물, [프로젝트 맥락](../jarvis-context/SKILL.md)을 확인한다. `flow: design`, `work: {"D1":"design"}`으로 [작업 기록](../jarvis-memory/SKILL.md)을 남긴다. `paths`에는 시안 또는 명세 파일과 관련 공용 컴포넌트·토큰 근거를 포함한다.
2. 파일 작성·갱신은 `mode: change`, `next: design`으로 [디자이너](../jarvis-workflow/references/designer.md)를 호출한다. 대화에서만 제안하거나 검토할 때는 `mode: verify`, `next: consult`로 읽기 전용 진행한다. 제안만 요청하면 결과를 반환하고 `stopped`로 끝낸다.
3. 디자이너는 [UI 설계](../jarvis-ui-design/SKILL.md)를 사용해 배정된 산출물을 전달한다. 실제 제품 코드나 외부 디자인 파일을 임의로 수정하지 않는다. 작성자는 `assignees`에 기록한다.
4. 변경본은 독립 리뷰 후 별도 QA가 [검증](../jarvis-verify/SKILL.md)한다. 자동 조건 `D1/states`와 `D1/system`에 더해 요청된 시안·화면별 조건을 검증한다. 검토만 요청하면 수정·리뷰 없이 QA가 확인한다. 시안 오류는 `cause: design`으로 디자이너에게 반환한다. 구현까지 요청한 경우에는 기능·이슈 플로우에서 별도 디자인 작업과 프론트 작업으로 연결한다.
