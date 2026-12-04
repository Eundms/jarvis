---
name: jarvis-reproduce
description: 수정 전 기준 버전에서 티켓의 실패를 재현하고 비교 기준을 확보한다.
---

티켓의 사전 조건, 입력과 절차를 원본 버전에 적용한다. 다른 변경이 들어간 작업 트리에서 발견한 증상을 그 변경과 구분해야 한다면, 같은 재현 테스트를 원본과 발견 시점 양쪽에서 실행해 결과를 기록한다. 담당이 정해졌으면 아래 직무 지침에서 재현 항목을 확인한다. 버전·환경·실행 절차·기대값·실제값·증거와 함께 재현 성공, 재현 불가, 실행 불가 중 하나를 반환한다. 재현되지 않으면 최초 관찰과 다른 조건 및 다음에 확인할 단서를 남긴다.

[백엔드](../jarvis-issue-workflow/references/backend.md) · [프론트엔드](../jarvis-issue-workflow/references/frontend.md) · [인프라](../jarvis-issue-workflow/references/infrastructure.md)
