---
name: jarvis-remove-duplication
description: 같은 이유로 함께 변경되는 중복 로직을 찾아 정책과 호출자별 차이를 보존하면서 통합한다.
---

# 중복 제거

코드 모양뿐 아니라 경계값, 권한과 변경 이력을 비교한다. 같은 규칙이면 소유 모듈을 한 곳으로 정하고 [함수 추출](../jarvis-extract-method/SKILL.md)이나 [컴포넌트 추출](../jarvis-extract-component/SKILL.md)을 적용한다. 기존 호출자를 하나씩 전환해 회귀 테스트를 실행하고 누락된 호출처와 새 의존 순환을 확인한다.
