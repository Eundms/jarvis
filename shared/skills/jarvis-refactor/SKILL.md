---
name: jarvis-refactor
description: 기존 동작을 보존하면서 함수·컴포넌트 추출, 중복 제거와 분기 단순화를 작은 단위로 수행한다.
---

# 리팩터링 실행

허용된 변경 경로와 저장된 기준값을 확인하고 다음 중 목표에 맞는 작업만 수행한다.

- [함수 추출](../jarvis-extract-method/SKILL.md)로 계산과 규칙을 분리한다.
- [컴포넌트 추출](../jarvis-extract-component/SKILL.md)로 UI의 데이터와 상태 경계를 정한다.
- [중복 제거](../jarvis-remove-duplication/SKILL.md)로 같은 정책을 한 곳에서 관리한다.
- [분기 단순화](../jarvis-simplify-logic/SKILL.md)로 중첩 조건을 정리한다.

한 단위마다 기존 동작 테스트를 재실행한다. 실패하면 범위를 더 넓히지 말고 해당 변경을 점검한다. 새로운 기능이나 발견한 버그는 별도 작업으로 남긴다. 마지막에 원래 문제와 최종 구조를 파일·호출 경로로 대조해 반환한다.
