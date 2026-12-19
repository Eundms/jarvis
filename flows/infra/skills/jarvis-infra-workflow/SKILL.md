---
name: jarvis-infra-workflow
description: Kubernetes GitOps 저장소의 선언, Helm 차트와 환경별 설정을 검토하거나 수정하고 클러스터에 배포하지 않고 로컬 검증한다.
---

# Kubernetes 인프라 검증 루프

통합 진입점에서 위임받았으면 배정된 단계만 실행하고 산출물을 조율자에게 반환한다. 다음 에이전트 호출, QA 결과에 따른 재배정, Jira 기록은 [조율자](../jarvis-workflow/SKILL.md)가 맡는다.

VVUE 작업을 직접 시작할 때는 먼저 [공통 Jira 착수·기록 절차](../jarvis-workflow/SKILL.md#vvue-작업-착수와-검증-기록)를 적용하고, 확인한 이슈 키를 아래 단계에 전달한다.

대상 리비전과 환경, 요청한 변경 또는 검증 조건을 확인한다. 읽기 전용 검증 요청은 저장소의 현재 선언을 그대로 입력으로 사용한다. Argo CD Application의 source 또는 sources, 차트 경로, releaseName, destination namespace와 values 적용 순서를 추적한다. Flux 저장소라면 대응하는 소스와 릴리스 선언을 따른다.

| 입력과 목적 | 실행할 단계 스킬 | 검증에 전달할 결과 |
|---|---|---|
| 선언된 배포 경로와 환경을 파악 | [gitops-workflow](../gitops-workflow/SKILL.md) | 저장소 내부 소스와 환경별 values 경로, 외부 소스 및 대상 환경 |
| Helm 차트 검토 또는 변경 | [helm-chart-scaffolding](../helm-chart-scaffolding/SKILL.md) | 차트와 실제 릴리스 입력, 예상 리소스 |
| 워크로드·Service 매니페스트 작성 또는 검토 | [k8s-manifest-generator](../k8s-manifest-generator/SKILL.md) | selector, Pod 레이블, 포트 등 확인할 연결 관계 |
| RBAC·NetworkPolicy 검토 | [k8s-security-policies](../k8s-security-policies/SKILL.md) | 대상 주체·리소스와 허용 범위에 대한 선언상 기대값 |

해당 스킬을 읽고 요청과 관련된 항목만 수행한다. 이 플로우의 종료점은 로컬 검증이다. 업스트림 문서의 설치·동기화·클러스터 조회 예시는 실행 단계에서 제외한다. GitOps 저장소에 변경을 푸시하는 것도 자동 배포를 일으킬 수 있으므로 작업 사본에서 검증한다.

검증할 커밋 또는 diff, 환경별 릴리스 입력, 기대 결과를 공통 스킬 `jarvis-verify`에 전달한다. Helm 차트는 지정된 values로 `helm lint`와 `helm template`을 실행하고, 렌더링된 문서에서 요청한 리소스 관계를 확인한다. 결과에는 리소스 종류·개수와 판정 근거를 남긴다. Secret 값이나 렌더링된 전체 YAML을 결과에 붙이지 않는다.

수정 요청에서 결함이 발견되면 실패한 환경과 원인을 해당 단계로 돌려보내고, 같은 입력과 영향을 받는 환경을 다시 검증한다. 검증만 요청받으면 실패와 미실행도 그대로 보고한다. 외부 차트가 없거나 클러스터가 있어야 확인 가능한 항목은 검사 범위와 사유를 명시한다.
