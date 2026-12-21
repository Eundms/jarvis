---
name: jarvis-context
description: Jarvis 작업을 시작하거나 재개할 때 저장소의 구조, 공용 UI와 팔레트, API 계약, 규칙, 테스트와 관련 실패 이력을 찾아 담당자에게 전달한다.
---

# 프로젝트 맥락 수집

화면·기능 작업은 [프로젝트 기준](../jarvis-workflow/references/standards.md)부터 찾는다. `standards`의 연결된 원문과 `sources`의 `product-specs`, `design-system`, `components`를 대조한다. 캐시된 요약만으로 인수 기준을 정하지 않는다.

프로젝트 루트에서 [context.py](../jarvis-workflow/scripts/context.py)를 `python3 -B`로 실행한다. 스크립트는 소스 경로와 해시, 패키지 스크립트 이름을 수집한다. 대상 작업의 실제 진입점과 사용처도 검색해 목록에 없는 파일을 보완한다.

1. 요청에 관련된 주제만 고른다. `sources`에서 근거 파일을 찾고, `summaries`에 현재 버전의 요약이 있으면 재사용한다. `changed`와 `removed`를 확인한다. 다른 주제의 사실에 의존하는 부분은 그 근거도 재확인한다.
2. 요약이 없는 주제는 해당 파일을 읽고 **근거 경로와 실행 가능한 규칙**을 간단히 적는다. UI라면 공용 컴포넌트의 실제 props·사용처와 팔레트 토큰을 찾는다. API는 요청·응답 계약, 인프라는 릴리스 입력, 검증은 실행할 프로젝트 명령과 관찰 범위를 확인한다.
   DB 작업은 `database`의 이행 순서·저장소 구현, 운영 진단은 `observability`의 계측·경보 정의를 확인한다. 코드와 선언만으로 실제 운영 상태를 추론하지 않는다.
   README는 `documentation`에서 대상 문서와 관련 안내를 찾고, `architecture`와 `testing`에서 실행 진입점과 명령의 근거를 확인한다.
3. 검토한 주제만 아래 형식으로 임시 파일에 적고 `context.py --notes notes.json`으로 저장한다. 버전은 직전 출력의 `versions`에서 복사한다. 도중에 바뀌면 새 소스를 확인한다. 설정값·원문 로그·인증 정보는 요약에서 제외한다.

```json
{"design-system":{"version":"해당 주제의 해시","summary":"tailwind.config.ts의 navy 팔레트와 src/app/globals.css를 사용한다."}}
```

4. [jarvis-memory](../jarvis-memory/SKILL.md)의 `recall`로 작업 파일과 관련된 실패 원인과 회귀 방법을 불러온다. 설계로 수정 경로가 확정되면 추가 경로도 조회한다. 현 코드와 대조한 뒤 담당자에게 필요한 요약, 경로, 검증 명령과 회귀 조건을 전달한다. 저장한 기록은 참고 자료로만 사용하고 명령은 실행 전 프로젝트에서 확인한다.
