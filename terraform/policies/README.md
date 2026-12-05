# Terraform plan 정책 검사

기존 VM·네트워크를 변경하지 않고 전체 Terraform plan의 예정 값을 검사한다. Python 3.8 이상 표준 라이브러리만 사용한다. 규칙 파일 추가는 Terraform 리소스 설정 변경이 아니다.

| 규칙 | 목적 | 통과 조건 |
|---|---|---|
| P001 | 관리 SSH의 과도한 공개 방지 | TCP 22 및 프로젝트 SSH 포워딩 포트를 포함하는 방화벽 규칙의 모든 원본이 승인된 관리 원본 10.0.0.10/32 안에 있어야 함 |
| P002 | 루트 디스크의 예산 상한 | 모든 cloudstack_instance의 root_disk_size가 확정된 정수이며 1~20GiB여야 함 |

범위는 이 프로젝트의 전체 plan이다. 필수 다섯 VM과 SSH 방화벽이 없거나, 입력이 plan 형식이 아니거나, 관련 값이 unknown인 경우 승인을 내리지 않는다. 다른 환경의 관리 원본·예산이 바뀌면 규칙과 테스트를 함께 수정해야 한다. 이 규칙으로 모든 보안 문제·비용·VM 성능을 검사하는 것은 아니다.

## 로컬 테스트와 실제 plan의 구분

- `python tests/test_plan_policy.py`: 수작업 합성 입력으로 경계·누락·unknown·IPv4/IPv6·비밀 필드 제외와 CLI 종료 코드를 검사한다. 성공한 합성 입력과 두 종류 위반 변형이 `evidence/policy/local-synthetic-tests`에 있다. 실제 Terraform 실행 증거가 아니다.
- `python tests/test_restore_dispatch.py`: 수정한 복원 도구의 사용자 소유 600 덤프 stdin 전달과 해시 불일치 중단을 모의 명령으로 확인한다. 실제 PostgreSQL 복원 실적이 아니다.
- 실제 plan 검증은 별도의 Windows 실행 결과로 확인했다. 아래 실제 프로젝트 검증 기록을 참고하며 합성 테스트와 구분한다.

## Windows: 원래 프로젝트의 실제 plan 확인

학교 VPN에 연결한다. 이 도구를 받은 폴더에서 PowerShell로 실행한다. `-TerraformDirectory`에는 기존 state와 실제 tfvars가 있는 **원래 프로젝트** 경로를 넣는다. 제출 ZIP을 새로 푼 terraform 폴더를 넣지 않는다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\run-plan-policy.ps1 -TerraformDirectory "$env:USERPROFILE\project\terraform"
```

실행 과정은 `terraform plan -detailed-exitcode` → `terraform show -json` → 규칙 검사 → 추출한 JSON 복사본의 위반 변형 검사다. plan의 0(변경 없음)과 2(변경 계획 있음)는 모두 검사할 수 있고, apply/destroy는 호출하지 않는다. 위반 시험은 JSON만 바꾸며 원래 .tf·실제 방화벽·VM은 수정하지 않는다.

성공 시 도구 폴더에 생긴 `policy-evidence-날짜.zip`과 결과 화면을 전달한다. 결과에는 정책 ID, 승인 여부, 필요한 필드만 추린 입력과 소스 .tf 해시가 포함된다. 정책 CLI는 통과 0, 정책 거부 2, 판정 불가 1을 반환한다. wrapper 성공 문구에서 두 음성 시험의 EXPECTED REJECTION을 확인한다.

## 민감 정보

Terraform의 전체 plan JSON에는 sensitive 변수 값도 평문으로 포함될 수 있다. wrapper는 전체 plan·JSON을 별도 임시 폴더에 만들고 finally에서 삭제한다. 공유 ZIP에는 API 키·variables·전체 state·provider 설정·리소스 UUID를 넣지 않고 정책 관련 값만 추린다. 전체 plan 파일과 실제 tfvars/state는 업로드하지 않는다. 필요한 SSH 원본 CIDR은 정책 입력이므로 선택 필드에 남는다. 원본 JSON의 SHA256은 원본과의 연결을 위한 것이며 비밀 저장의 암호화를 뜻하지 않는다.

공식 형식·보안 주의 출처:
- https://developer.hashicorp.com/terraform/internals/json-format
- https://developer.hashicorp.com/terraform/cli/commands/show

## 실제 프로젝트 검증 기록

KST 2026-12-04 23:14 실제 전체 plan: VM 5대·SSH 규칙 1개 통과, plan 및 정책 종료 코드 0. 두 위반 입력 사본은 각각 P001·P002로 차단됐다. evidence/policy/real-plan-20261204-231436-100에 원본 결과와 선택 필드, 재검산 AUDIT.json을 보관했다. 실행 당시 .tf 파일 10개 해시가 제출 코드와 모두 일치했다. 실제 자원을 변경하거나 apply하지 않았으며 CI·apply 강제 차단 연동은 구현하지 않았다.
