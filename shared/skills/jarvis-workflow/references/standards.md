# 프로젝트 기준의 작성과 재사용

프로젝트에 유지할 규칙은 버전 관리 가능한 문서로 남긴다. 프로젝트의 기존 문서·Spec Kit·디자인 시스템을 우선한다. 원본이 없을 때만 기획자가 `docs/product/screens/`와 `docs/product/features/`, 디자이너가 `docs/design-system/`에 필요한 문서를 만든다. 읽기 전용 요청, 단순 구현이나 설치만으로 이 파일들을 만들지 않는다.

## 기준 목록

`docs/jarvis/standards.json`은 원본을 찾고 영향 범위를 확인하는 색인이다. 실제 근거가 있는 항목만 등록하고 기존 ID는 유지한다. 아래는 형식 예시다.

```json
{
  "SCR-SEARCH": {
    "kind": "screen", "status": "approved", "basis": "검색 화면 요구사항 2절",
    "path": "docs/product/screens/search.md", "scope": ["src/search"],
    "uses": ["FEAT-SEARCH", "DS-BUTTON"]
  },
  "FEAT-SEARCH": {
    "kind": "feature", "status": "approved", "basis": "기존 명세 AC-1",
    "path": "specs/search/spec.md", "scope": ["api/search.py"]
  },
  "DS-BUTTON": {
    "kind": "system", "status": "approved", "basis": "기존 공용 버튼 규약",
    "path": "docs/design-system/button.md", "scope": ["ui/Button.tsx"]
  }
}
```

- `path`는 저장소 안의 기존 Markdown·MDX·RST 문서다. `scope`는 영향을 받는 구현 파일 또는 디렉터리의 프로젝트 상대 경로다. 파일명 추측이나 글로브를 사용하지 않는다. `uses`는 함께 읽어야 하는 ID 목록이다. 예를 들어 화면은 기능 정책과 디자인 규칙을 연결한다. 토큰 선언과 공용 컴포넌트 파일은 검증할 작업의 `paths`에도 포함한다.
- `approved`는 사용자 결정이나 프로젝트에서 이미 확정된 규칙에 한해 출처를 `basis`에 기록한다. 단순히 구현돼 있거나 검증을 통과했다는 이유로 확정하지 않는다. 미결정안은 `draft`로 분리하고 기존 확정본을 유지한다. `retired`는 적용을 종료한 이력이다. 확정본이 미확정 항목이나 폐기한 항목을 참조할 수 없다.
- 기획자가 정책, 디자이너가 디자인 규칙을 관리한다. 의도적인 변경은 사용자 요청과 변경 사유, 이전·이후, 영향을 받는 화면·기능·테스트를 기록한다. `context.py`의 `used_by`에서 해당 기준을 직접·간접 참조하는 확정 화면과 기능을 검토한 뒤 갱신한다. 문서 중복이나 충돌은 근거를 제시하고 해결되지 않은 결정만 사용자에게 확인한다.

## 구현과 검증

프로젝트 루트에서 `python3 -B .agents/skills/jarvis-workflow/scripts/standards.py src/search/page.tsx`로 작업을 저장하기 전에 적용 범위를 확인할 수 있다. Claude Code에서는 `.claude/skills`를 사용한다. `direct`는 직접 연결 ID, `standards`는 참조를 따라 확장한 확정 문서, `drafts`는 자동 적용에서 제외한 초안이다. 경로별 결과가 비어 있으면 기존 문서와 실제 연결 경로를 확인한다.

1. [맥락 확인](../../jarvis-context/SKILL.md)에서 `standards`, `product-specs`, `design-system`, `components`를 보고 관련 원문과 결정 근거를 읽는다. 목록이 없어도 기존 명세와 토큰을 직접 대조하고 근거 파일과 ID를 `paths`, `required`에 넣는다. `standards_error`가 있으면 먼저 원인을 확인한다. 코드의 기존 동작과 기획 의도가 충돌하면 임의로 하나를 덮어쓰지 않는다.
2. 구현 전에 [인계](../../jarvis-memory/SKILL.md)에 실제 대상 경로와 관련 ID를 `"bindings":{"F1":["SCR-SEARCH"]}`처럼 연결한다. 단일 작업에서는 경로로 찾은 기준이 자동 추가된다. 여러 담당자가 있거나 새 경로라면 업무별 연결을 직접 지정한다. 설계와 프론트 구현이 같은 기준을 따르면 두 ID에 모두 연결한다.
3. 저장 결과의 `standards`에 있는 문서 원문과 연결된 규칙을 담당자·독립 리뷰어·QA 모두 읽는다. 행동·표시 규칙, 인수 조건 ID와 검증 입력을 작업에 전달한다. 화면은 기획한 성공·실패·복구와 디자인 토큰·공용 컴포넌트 사용을 모두 확인한다.
4. 조율자가 추가한 `F1/ref/SCR-SEARCH` 등의 자동 조건마다 `evidence`에 기준 ID와 관련 절, 실제 확인한 코드·실행 근거를 적는다. 예를 들어 `SCR-SEARCH AC-2, 결과 0건에서 검색어 수정 버튼 노출, search.test.ts 28행`이다. 의도와 다른 구현은 원래 구현자에게, 시안 오류는 디자이너에게, 요구 충돌은 기획자에게 보낸다. 실패를 없애기 위해 기준 문서를 수정하지 않는다.
5. 대상 문서나 목록이 바뀌면 검증 버전을 다시 확인한다. 연결된 기준이 실제로 바뀐 작업은 새 기준으로 별도 작업을 시작한다. 승인된 기준 변경과 제품 적용이 함께 필요하면 기준 작업을 먼저 검토하고 그 결과를 제품 작업에 인계한다.
