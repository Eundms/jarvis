# Jarvis 이슈 처리 워크플로

테스트에서 발견한 문제를 티켓으로 정리하고, 담당 직무가 재현·수정·검증한 결과를 남긴다.

## 설치

Python 3.10 이상에서 Jarvis 소스의 `jarvis.py`를 실행한다.

```sh
python3 jarvis.py init /path/to/project
```

Codex와 Claude Code용 프로젝트 스킬, 그리고 Jira 프로젝트 설정을 설치한다. 기본 티켓 대상은 [Jira KAN 보드](https://eundmswork.atlassian.net/jira/software/projects/KAN/boards/2?filter=&groupBy=none)다. vvue(KAN)에서는 기본 업무 유형으로 작업(Task)을 사용한다. 다른 프로젝트는 설치된 `.jarvis/jira.json`을 편집한다. 재실행 시 동일 파일은 재사용하며, 다른 내용의 파일이 있으면 경로를 출력하고 설치를 중단한다.

설치 대상 프로젝트에서 Codex는 `$jarvis-issue-workflow`, Claude Code는 `/jarvis-issue-workflow`로 호출한다.

## 실행 흐름

1. 테스트하고 환경·기대 결과·실제 결과를 기록한다.
2. 테스트 결과를 공통 양식으로 티켓화한다.
3. 이슈 유형과 담당 직무를 지정한다.
4. 원본 버전에서 같은 시나리오를 재현한다.
5. 수정 계획을 기록하고 코드나 설정을 변경한다.
6. 같은 시나리오로 다시 테스트하고 관련 회귀를 확인한다.
7. 티켓별 수정 전후 결과를 정리한다.

- [공통 티켓 양식](skills/jarvis-issue-workflow/assets/ticket.md)
- [수정 전후 결과표](skills/jarvis-issue-workflow/assets/results.md)
- [백엔드](skills/jarvis-issue-workflow/references/backend.md) · [프론트엔드](skills/jarvis-issue-workflow/references/frontend.md) · [인프라](skills/jarvis-issue-workflow/references/infrastructure.md)
- [Jira 연동](skills/jarvis-issue-workflow/references/jira.md)
- [쀼 적용 예시](examples/couple-calendar.md)
