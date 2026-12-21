# 직군과 업무 유형

조율자가 자연어 요청에서 바꿀 대상과 완료 기준을 각각 찾는다. `work`의 영역이 직군을 결정하고 `activities`가 같은 직군이 쓸 스킬을 결정한다. 하나의 목표마다 작업 ID를 하나씩 사용한다. 같은 담당자의 여러 작업도 별도 ID로 추적한다. 지원 목록은 `python3 -B .agents/skills/jarvis-workflow/scripts/team.py`로 확인한다.

- 기능 개발과 이슈 처리의 앱 작업은 기본 `feature`, `fix`다. 원래 플로우의 명세·재현 절차와 인수 조건 ID를 유지한다. `readme`와 `design` 영역에는 문서화와 디자인이 자동 배정된다.
- 기존 구조 개선은 `refactor`, 측정 가능한 자원·지연 개선은 `performance`, 명시된 기술 부채 제거는 `debt`, 방어적 보안 개선은 `security`다. 유지보수에서 이 유형을 명시한다. 동일 코드에서 목표가 연속적이면 앞 작업 완료본을 다음 작업의 기준으로 새 작업을 시작한다.
- 여러 모듈의 책임이 바뀌면 `signals: ["cross-module"]`로 Tech Lead를 부른다. 기술 부채, 성능, 보안에는 각각 Tech Lead, 성능 담당자, 보안 담당자가 자동 참여한다. 좁은 리팩터링에는 추가 리드를 부르지 않는다.
- [인계 저장](../../jarvis-memory/SKILL.md) 결과의 `skills`는 작업별 공통 단계다. 각 역할이 맡은 단계만 읽는다. 최종 `jarvis-verify`는 독립 QA가 맡는다. 설계·개발·문서 작업은 `assignees`에 실제 담당자를 기록한다. 변경 전 분석·측정에 참여한 별도 에이전트는 `analysts`에 넣어 독립 리뷰와 QA에서 제외한다.

## 기준 기록

최초 분석은 `next: consult`를 쓴다. 변경 전에 관찰한 결과를 아래처럼 `next: baseline`으로 저장한다. 예시의 두 작업은 독립된 변경이다. `paths`에 실제 대상과 검증 파일을 모두 지정한다.

```json
{"flow":"maintenance","mode":"change","goal":"중복 제거 및 조회 최적화","next":"baseline",
 "paths":["summary.py","search.py","tests.py"],"handoff":"동작 및 측정 기준 확인",
 "work":{"R1":"service","P1":"query"},"activities":{"R1":"refactor","P1":"performance"},
 "baselines":{
   "R1":{"behavior":"합계 예제 8건 일치","evidence":"tests.py 합계 테스트","problem":"세 곳의 중복 합계식","goal":"공통 함수 한 곳에서 합계 계산"},
   "P1":{"behavior":"검색 결과 10건 순서 일치","evidence":"tests.py 쿼리 카운터","metric":"queries","unit":"count","conditions":"로컬 동일 표본 10건, 캐시 꺼짐","direction":"lower","value":11,"target":2}
 }}
```

기준을 저장하면 버전이 자동 부여된다. 다음 인계에서는 `baselines`를 생략한다. 최초 목표와 근거는 재시도 중에도 유지한다. 업무별 자동 조건은 `required`에 합쳐진다. 사용자 지정 조건과 회귀 항목은 계속 포함한다. 분석만 요청받은 경우 기준값을 지어내지 않고 `stopped`에서 종료한다.

## QA 제출

리뷰어는 코드와 비교 근거를 검토한다. QA는 원래 입력을 직접 실행한다. [공통 보고서 형식](dispatch.md#qa-인계)에서 자동 ID를 그대로 사용한다.

| 자동 ID 끝부분 | 통과 근거 |
|---|---|
| `/behavior` | QA가 같은 확인을 다시 수행한다. 성공 시 `expected`, `actual`에 기준의 `behavior`와 같은 정규화 문자열을 쓰고 독립 실행 근거를 `evidence`에 적는다. |
| `/structure`, `/debt` | `expected`에 원래 `goal`, `actual`에 실제 구조와 제거 결과를 적고 근거 경로를 확인한다. |
| `/measurement` | 아래처럼 QA가 직접 얻은 `sample`을 추가한다. 동일 지표·단위·조건에서 기준보다 개선되고 선택적 `target`도 만족해야 한다. |
| `/protection`, `/regression` | 취약했던 경계의 보호 동작과 기존 정상 처리 각각을 검증한다. |
| `/states`, `/system` | 흐름과 상태별 동작, 공용 컴포넌트·토큰 사용 근거를 분리한다. 실제 렌더링이 필요한 조건은 따로 둔다. |

```json
{"id":"P1/measurement","status":"pass","expected":"2회 이하","actual":"2회",
 "sample":{"metric":"queries","unit":"count","conditions":"로컬 동일 표본 10건, 캐시 꺼짐","value":2},
 "evidence":"tests.py 동일 입력에서 쿼리 카운터 2회"}
```

미달·회귀는 `fail`로 원인과 재현 근거를 보내고 실행 불가·조건 불일치는 `not_run`으로 보고한다. 잘못된 통과 보고가 거부되면 실제 관측에 따라 판정을 정정한다. 기준값을 바꾸거나 미실행을 통과로 제출하지 않는다.
