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

전체 처리는 `jarvis-issue-workflow`로 시작한다. 각 단계도 독립적으로 호출할 수 있다. 예를 들어 이미 수정된 티켓의 재검증만 요청하려면 Codex에서 `$jarvis-verify`, Claude Code에서 `/jarvis-verify`를 사용하고 티켓과 변경 위치를 전달한다.

| 단계 스킬 | 다음 단계에 전달하는 결과 |
|---|---|
| `jarvis-observe` | 시나리오별 관찰 기록 |
| `jarvis-ticket` | 실패별 티켓 초안 또는 Jira 키 |
| `jarvis-triage` | 기대 동작, 유형, 담당 직무 |
| `jarvis-reproduce` | 수정 전 재현 절차와 증거 |
| `jarvis-fix` | 변경 내용과 검증할 범위 |
| `jarvis-verify` | 동일 시나리오 및 회귀 검증 결과 |
| `jarvis-report` | 티켓별 수정 전후 결과와 남은 작업 |

상위 스킬은 티켓마다 결과를 보고 다음 단계를 고른다. 검증에서 실패하면 그 증거를 수정 스킬에 넘기고 변경 후 다시 검증한다. 검증을 통과하거나 진행이 막히면 결과를 기록하고 다음 티켓으로 넘어간다.

- [공통 티켓 양식](skills/jarvis-issue-workflow/assets/ticket.md)
- [수정 전후 결과표](skills/jarvis-issue-workflow/assets/results.md)
- [백엔드](skills/jarvis-issue-workflow/references/backend.md) · [프론트엔드](skills/jarvis-issue-workflow/references/frontend.md) · [인프라](skills/jarvis-issue-workflow/references/infrastructure.md)
- [Jira 연동](skills/jarvis-issue-workflow/references/jira.md)
- [쀼 적용 예시](examples/couple-calendar.md)
