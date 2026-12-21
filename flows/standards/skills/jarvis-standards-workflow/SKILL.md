---
name: jarvis-standards-workflow
description: 프로젝트에 장기적으로 적용할 화면·기능 기획서와 디자인 시스템을 구축·정리·갱신하거나 기존 기준과 구현의 차이를 감사한다.
---

# 프로젝트 기획과 디자인 기준 관리

통합 호출과 직접 호출 모두 [위임](../jarvis-workflow/references/dispatch.md)과 [기준 관리](../jarvis-workflow/references/standards.md)를 따른다. 운영·저장소 변경 권한을 확대하지 않는다. 위임받은 에이전트는 맡은 단계만 수행한다.

변경 작업은 조율자가 [프로젝트 티켓 설정](../jarvis-workflow/SKILL.md#프로젝트-티켓-설정)을 확인하고 작업 ID와 티켓을 연결한 뒤 시작한다.

1. 조율자가 기존 문서와 코드를 조사하고 `flow: standards`, `next: consult`로 작업을 시작한다. `work: {"P1":"product-plan","D1":"design-system"}`에서 필요한 역할만 배정한다. `paths`에 기존·신규 문서와 근거 파일을 포함한다. 검토만 요청하면 `mode: verify`에서 파일을 만들지 않고 현황과 불일치를 보고한다.
2. 작성·갱신은 `mode: change`다. `next: planner`에서 기획자가 [화면·기능 기준](../jarvis-product-spec/SKILL.md)을, `next: design`에서 디자이너가 [디자인 시스템](../jarvis-design-system/SKILL.md)을 관리한다. 문서와 목록 항목 초안을 분리해서 받고 여러 담당자가 같은 파일을 동시에 수정하지 않도록 한다. 제품 코드·서비스·외부 디자인 도구는 변경하지 않는다.
3. 조율자가 확정 근거·연결·적용 범위를 대조하고 `docs/jarvis/standards.json`을 병합한다. 변경 전후의 영향 목록과 문서별 실제 작성자를 기록한다. 제안만 요청했거나 기존 문서가 정확하고 수정 사항이 없으면 `stopped`로 종료한다.
4. 조율자가 `assignees`와 추가 조건을 저장한다. 독립 리뷰와 QA에서 `/intent`, `/acceptance`는 기획 의도와 인수 조건, `/tokens`, `/components`는 토큰과 컴포넌트 근거를 각각 대조한다. 코드와 다른 제안이 확정된 사실처럼 적히지 않았는지 확인한다. 불일치는 기획 또는 디자이너에게 인계한다. 통과해도 초안을 자동으로 확정하지 않는다.
