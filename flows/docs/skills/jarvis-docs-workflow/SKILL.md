---
name: jarvis-docs-workflow
description: README 신규 작성·업데이트·정합성 검토가 주목적인 요청을 문서화 담당자에게 배정하고 독립 리뷰와 QA를 조율한다.
---

# README 문서화

직접 호출하면 [통합 진입점](../jarvis-workflow/SKILL.md)의 [위임 절차](../jarvis-workflow/references/dispatch.md)를 따른다. 위임받은 에이전트는 맡은 단계만 실행한다.

변경 작업은 조율자가 [프로젝트 티켓 설정](../jarvis-workflow/SKILL.md#프로젝트-티켓-설정)을 확인하고 작업 ID와 티켓을 연결한 뒤 시작한다.

1. 조율자가 [맥락](../jarvis-context/SKILL.md)에서 문서 위치와 실행 근거를 확인한다. [작업 기록](../jarvis-memory/SKILL.md)에 `flow: docs`, `work: {"DOC-1":"readme"}`를 넣고 `paths`에 대상 README와 근거 파일을 함께 지정한다. 아직 없는 README도 경로를 포함한다.
2. 작성·갱신은 `mode: change`, `next: document`로 [문서화 담당자](../jarvis-workflow/references/documentation.md)를 호출한다. 검토·초안만 요청받으면 `mode: verify`, `next: consult`로 작업한다. 초안만 요청했거나 이미 문서가 정확해 변경이 없으면 근거를 남기고 `stopped`로 종료한다. 정합성 검증 요청은 수정 없이 QA로 보낸다.
3. 조율자가 실제 담당자 ID를 `assignees`에 기록하고 문서별 검증 조건을 `required`로 연결한다. 예를 들어 `{"QUICKSTART":"DOC-1","LINKS":"DOC-1"}`이다. 변경본은 `next: review`로 [독립 리뷰](../jarvis-review/SKILL.md)를 거친 뒤 별도 QA가 [공통 검증](../jarvis-verify/SKILL.md#readme-검증)을 실행한다.
4. 부정확한 명령·경로·설명은 해당 문서 작업의 `implementation` 결함으로 기록한다. 수정 후 새 버전에서 전체 조건을 재검증한다. 검증 전용의 미통과 항목은 수정 없이 보고한다. 제품 결함은 근거와 함께 별도 이슈 후보로 남긴다.
