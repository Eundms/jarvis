---
name: jarvis-maintenance-workflow
description: 기존 동작을 유지하는 리팩터링, 성능 개선, 기술 부채 해소와 방어적 보안 개선을 변경 전 기준부터 독립 QA까지 진행한다.
---

# 유지보수 플로우

직접 호출하면 [통합 진입점](../jarvis-workflow/SKILL.md)의 위임과 기록 절차를 적용한다. 위임받으면 담당 단계만 수행한다. 요청한 종료 지점과 허용된 경로를 먼저 확인한다.

변경 작업은 조율자가 [프로젝트 티켓 설정](../jarvis-workflow/SKILL.md#프로젝트-티켓-설정)을 확인하고 작업 ID와 티켓을 연결한 뒤 시작한다.

1. 조율자가 [맥락](../jarvis-context/SKILL.md)과 [작업 기록](../jarvis-memory/SKILL.md)을 읽는다. `flow: maintenance`, `next: consult`로 [업무별 인계 규격](../jarvis-workflow/references/activities.md)에 따라 영역과 업무 유형을 지정한다. 반환된 `team`, `owners`, `skills`로 실제 역할을 호출한다. 분석·계획 요청은 변경 없이 결과를 남기고 `stopped`에서 끝낸다.
2. 담당자가 [분석](../jarvis-code-analysis/SKILL.md)한다. 여러 모듈의 책임이 바뀌거나 기술 부채를 정리하면 [Tech Lead](../jarvis-workflow/references/tech-lead.md)가 순서와 범위를 검토한다. 리팩터링·부채는 [변경 계획](../jarvis-refactor-plan/SKILL.md), 성능은 성능 담당자의 [기준 측정](../jarvis-benchmark/SKILL.md)을 준비한다. 변경 전 [동작 검증](../jarvis-characterize/SKILL.md)과 근거를 `next: baseline`으로 저장한다. 보안 개선은 별도 허용·거부 조건으로 진행한다.
3. 수정 권한이 있으면 `next: developer`로 저장한다. 직군별 담당자가 [리팩터링](../jarvis-refactor/SKILL.md), [성능 개선](../jarvis-optimize/SKILL.md), [보안 개선](../jarvis-harden/SKILL.md) 중 배정된 작업을 수행한다. 각 단계에서 회귀를 확인한다. 사용법에 영향이 있으면 [문서 절차](../jarvis-workflow/references/dispatch.md#문서-작업)를 적용한다.
4. 조율자가 실제 작성자 ID와 필수 조건을 포함해 `next: review`로 저장한다. [독립 리뷰](../jarvis-review/SKILL.md)가 통과하면 별도 QA가 [공통 검증](../jarvis-verify/SKILL.md)을 실행한다. 변경 전 근거와 동일한 조건으로 비교하고 실제 결과를 기록한다. 검증만 요청하면 수정·리뷰를 건너뛰고 허용된 두 버전의 근거로만 검증한다. 근거가 없으면 `blocked`로 남긴다.
5. [재배정](../jarvis-workflow/references/dispatch.md#결과-처리) 때 최초 기준과 업무 유형을 유지하고 통합 버전에서 다시 검증한다. 최종 보고에 동작 보존 근거와 실제 구조 또는 수치 변화, 남은 위험을 포함한다.
