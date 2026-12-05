# 모의 대학 합격자 조회 서비스

인프라 설계 및 구축 · 남재현 교수 · 32223745 이효빈

LB 2대·APP 2대·DATA 1대를 구성하고 Terraform 삭제 후 재구축, 조회 부하, Nginx 장애 전환, 예약 백업과 복원, 접근 제어를 검증한 프로젝트다. 보고서는 docs/REPORT.pdf와 docs/REPORT.md다. 확인된 실행 기록은 evidence에 포함했다.

아래 설치 명령은 새 실습 VM을 재현하기 위한 절차다. 현재 운영 서버에는 이미 설치·검증을 수행했다. API 키·실제 비밀번호와 state는 포함하지 않았으며, 실행 시 환경에 맞는 값을 직접 입력한다. 통합 원클릭 복구는 구현하지 않았다.

## 구성

| VM | 주소 | 역할 | SSH 포트 |
|---|---|---|---|
| lb01 | 192.168.50.10 | Nginx + Keepalived, 우선순위 150 | 2210 |
| lb02 | 192.168.50.11 | Nginx + Keepalived, 우선순위 100 | 2211 |
| app01 | 192.168.50.20 | Flask 화면·API + Gunicorn | 2201 |
| app02 | 192.168.50.21 | 동일 앱 복제본 | 2202 |
| data01 | 192.168.50.30 | PostgreSQL + Redis + Prometheus | 2230 |

VIP는 192.168.50.100. 현재 SSH 접속 IP는 10.0.1.92이나 네트워크 재생성 시 바뀔 수 있다.
주소는 실습 구성값이다. 최종 보고서·화면의 민감정보 마스킹은 별도로 수행한다.
두 앱은 각각 프론트 화면과 백엔드를 함께 제공한다. LB는 Active/Standby이고 앱은 요청을 분산한다.
DATA, CloudStack 가상 라우터, 접근용 SSH 터널에는 여전히 단일 장애점이 있다.

## 파일

- `app/`: 수집한 앱 코드, 화면, 고정 버전 Python 의존성.
- `config/`: 수집한 Nginx, Keepalived, Prometheus, systemd 설정.
- `database/schema.sql`: 실제 DB에서 추출한 테이블·인덱스·테이블 SELECT 권한. 역할 자체는 포함하지 않는다.
- `database/roles.sql`, `permissions.sql`: 재구축용 역할·접속·스키마 권한.
- `database/seed-demo.sql`, `seed-load.sql`: 초기 3명과 부하 테스트 1,000명.
- `scripts/`: 새 VM 설치, 로컬 비밀번호 입력, 백업·검증 복원 스크립트.
- `terraform/`: 원본 `.tf`를 모았으며 output 선언만 `outputs.tf`로 옮김. 리소스 주소와 값은 유지.
- `docs/REQUIREMENTS-CHECK.md`: 실제 파일 검토 결과와 남은 요구사항.

공개 시연용 조회 비밀번호 `TestPass123!`는 가상 지원자에게만 사용한다.
DB 역할 비밀번호, Redis 비밀번호, Ubuntu 비밀번호, API 비밀키와 다르다.

## 1. Terraform 준비 (Windows PowerShell)

새 실습 환경에서 별도 폴더에 해제한다.
`terraform.tfvars.example`을 `terraform.tfvars`로 복사하고 API 키와 환경 ID를 로컬에서 입력한다.
`terraform/.terraform.lock.hcl`은 2026-12-04 PC의 제출 폴더에서 terraform init으로 생성한 실제 파일을 포함했다. cloudstack/cloudstack 0.5.0과 배포물 해시를 기록한다. 과거 재구축 당시의 잠금 파일과 동일하다고 확인한 것은 아니다. 새 환경에서 init 후 변경이 생기면 확인하고 보관한다.

```powershell
cd .\terraform
terraform init
terraform fmt -check
terraform validate
tflint --init
tflint --format compact
```

### 라우터 IP·ID의 수동 발견 단계

현재 코드는 `router_ip`, `router_ip_id`를 입력받는다. 네트워크가 바뀌면 기존 값을 재사용하지 않는다.
완전 자동화가 구현된 것처럼 보고하지 않는다.
**빈 새 환경에서만** 다음의 최초 부트스트랩 단계를 사용한다. 기존 환경에는 적용하지 않는다.

1. example의 router 두 값은 임시 문자열로 두고, 나머지 실제 환경 값과 API 인증을 입력한다.
2. VM과 네트워크·egress만 계획한다. 기존 상태를 옮겨오는 경우에는 이 절차를 사용하지 않는다.

```powershell
terraform plan -input=false -out=bootstrap.tfplan -target=cloudstack_instance.app01 -target=cloudstack_instance.app02 -target=cloudstack_instance.data01 -target=cloudstack_instance.lb01 -target=cloudstack_instance.lb02 -target=cloudstack_egress_firewall.project
terraform apply bootstrap.tfplan
```

3. DKU Cloud에서 생성된 프로젝트 네트워크의 Source NAT IP·ID를 확인해 tfvars에 입력한다.
4. 전체 계획으로 SSH 포워딩·방화벽을 생성하고 누락 리소스를 확인한다.

```powershell
terraform plan -input=false -out=tfplan
terraform apply tfplan
```

target은 수동 발견이 필요한 최초 단계에만 사용한다. 이후 작업과 최종 검증은 전체 plan으로 한다.
SSH 방화벽 원본 주소는 현재 `10.0.0.10/32`이다. 재구축 환경에서 실제 변환 후 접속 주소가 같은지 확인한다.
API 키·state·tfplan·실제 tfvars는 제출하거나 공유하지 않는다.

## 2. 서버에 묶음 배치

각 새 VM의 ubuntu 홈에 묶음을 올려 `~/project-bundle` 아래 해제한다.
Windows 경로의 파일을 Linux SSH 창에서 실행하지 않는다.
`~/project-bundle`에는 app/config/database/scripts가 같은 최상위에 있어야 한다.
앱 실제 설치 위치는 서비스 파일과 같은 `~/project`다.
VM 템플릿 초기 Ubuntu 비밀번호는 학교 콘솔에서 확인하고 필요 시 변경한다.

## 3. DATA 설치 (새 DATA SSH 창)

```bash
cd ~/project-bundle
bash scripts/install-data.sh
```

`project_app`에 사용할 새 DB 비밀번호와 Redis에 사용할 별도 16자 이상 비밀번호를 입력한다.
서비스가 외부 연결을 수락하는 주소는 loopback과 DATA 사설 IP로 제한한다.
스크립트는 기존 project_db를 발견하면 초기화를 중단한다.
부분 실패 시 원인을 확인한 후 복구한다. 진행을 위해 기존 DB를 임의 삭제하지 않는다.

현재 구성의 DATA 방화벽 규칙을 재현한다. **현재 SSH의 실제 원본 주소가 10.0.0.10인지 먼저 확인한다.**
다른 경우 해당 SSH 허용 주소를 수정한 다음 활성화한다.

```bash
echo "$SSH_CONNECTION"
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 10.0.0.10 to any port 22 proto tcp
sudo ufw allow from 192.168.50.20 to any port 5432 proto tcp
sudo ufw allow from 192.168.50.21 to any port 5432 proto tcp
sudo ufw allow from 192.168.50.20 to any port 6379 proto tcp
sudo ufw allow from 192.168.50.21 to any port 6379 proto tcp
sudo ufw enable
sudo ufw status numbered
```

APP/LB의 UFW는 수집·검증 당시 비활성이었으며, 아래 재현 절차에서도 별도 호스트 방화벽을 자동 설정하지 않는다.
별도 정책을 적용하면 LB→APP8000, DATA→각 노드9100, LB 간 VRRP(IP protocol112), 관리 SSH를 고려해야 한다.
현재 Prometheus는 DATA 내부 loopback9090을 SSH 터널로 조회한다. 호스트의 실제 listen 주소는 따로 점검한다.

## 4. APP 설치 (새 APP1과 APP2에서 각각)

```bash
cd ~/project-bundle
bash scripts/install-app.sh
```

DATA에서 설정한 **동일 DB 비밀번호와 동일 Redis 비밀번호**를 각각 입력한다.
입력값은 앱 디렉터리의 `db.pgpass`, `.redis-password`에 mode600으로 저장하며 출력하지 않는다.
이미 존재하는 비밀 파일은 덮어쓰지 않는다.
두 APP 모두 `/readyz`가 성공하는지 확인한다. 이 엔드포인트는 DB 연결을 검사하며 Redis 상태는 검사하지 않는다.

## 5. LB 설치 (새 LB에서 각각)

LB1:

```bash
cd ~/project-bundle
bash scripts/install-lb.sh lb01
```

LB2:

```bash
cd ~/project-bundle
bash scripts/install-lb.sh lb02
```

두 LB의 ens3를 확인하고 VIP가 하나의 노드에만 있는지 확인한다.
APP 창에서 `curl -i --max-time 5 http://192.168.50.100/healthz`를 실행한다.
기존 CloudStack에서는 VIP 통신이 성공했다. 다른 네트워크에서는 추가 IP와 VRRP 허용 여부를 별도로 검증한다.

## 6. PC 접근과 부하 테스트

Windows PowerShell 별도 창에 터널을 유지한다. 재구축 시 아래 IP는 새 router_ip로 바꾼다.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18081:192.168.50.100:80 -p 2211 ubuntu@10.0.1.92
```

브라우저 `http://127.0.0.1:18081/`. 다른 PowerShell에서:

```powershell
k6 run -e RATE=1 -e DURATION=30s .\tests\lookup.js
k6 run -e RATE=10 -e DURATION=2m .\tests\lookup.js
k6 run .\tests\s2-growth.js
```

성공 조회는 DB에 들어간 20260001~20260003, 테스트 비밀번호를 사용한다.
부하 스크립트는 20261001~20262000 중 무작위로 조회한다.
S2는 1→10 RPS의 트래픽 패턴을 재현한다. 실행 도중 실제 발표 설정을 바꾸거나 VM 수를 자동 증설하지 않는다.
원본 실험은 Windows→LB2 SSH 터널→VIP→APP 경로이며 SSH·네트워크 지연이 측정값에 포함된다.

## 7. 모니터링

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:19090:127.0.0.1:9090 -p 2230 ubuntu@10.0.1.92
```

`http://127.0.0.1:19090/graph`에서 노드 상태는 `up{job="project_nodes"}`.
CPU 사용률은 `100 * (1 - avg by(node)(rate(node_cpu_seconds_total{job="project_nodes",mode="idle"}[1m])))`.
1분 구간 평균이므로 급격한 부하도 그래프에 점진적으로 반영된다.
이 CPU 식은 idle 이외의 시간이며 iowait/steal 등을 구분하는 추가 분석은 별도다.

## 8. 백업과 별도 DB 복원 검증 (DATA)

```bash
cd ~/project-bundle
bash scripts/backup-db.sh
# 출력된 실제 파일 경로를 넣는다.
bash scripts/verify-restore.sh /home/ubuntu/project-backups/실제파일.dump
```

검증 DB는 보존되며 운영 DB를 삭제하지 않는다. 이후 PC로 dump와 sha256을 복사해 별도 보관한다.
DB 덤프만으로 역할·OS 설정·Redis 설정이 복원되지 않는다. 새 서버에는 먼저 역할·기반 설정이 필요하다.
덤프에서 운영 DB를 복구할 때는 새 운영 DB를 만들고 데이터를 복원하는 별도 절차를 사용한다.
검증 스크립트의 시간은 pg_restore만의 소요 시간이며 전체 장애 RTO가 아니다.
위 명령은 수동 백업과 복원 확인 절차다. 정기 백업은 아래의 systemd 예약 백업으로 별도 구현·검증했다. 자동 외부 복사와 보관 기간 삭제는 구현하지 않았으므로 고정 RPO를 보장하지 않는다.

## 9. 완료한 검증과 증거

- Terraform으로 프로젝트 네트워크와 다섯 VM·egress·SSH 접근 규칙을 생성했다. 삭제 시 잔존 VM은 콘솔에서 expunge했고, 네트워크 삭제 후 새 자원을 생성했다. 마지막 전체 plan은 No changes였다. 증거는 evidence/terraform과 evidence/rebuild에 있다.
- fmt·validate·TFLint 통과와 required_version 경고 수정을 확인했다. 최초 검사 원본은 evidence/terraform/static-checks.txt다. 2026-12-04 KST 13:12:41에 PC 제출 폴더에서 다시 검사한 원본은 evidence/terraform/final-static-checks-20261204-131241.txt이며 세 종료 코드는 모두 0이다. 과거 02:36 재구축용 코드 검사 출력은 전사본으로 구분했다.
- 고정 부하 APP 1대/2대·캐시 ON/OFF 원본과 추가 S1 두 회차·S2 네 회차 원본을 보존했다. 해석과 한계는 docs/REPORT.md와 scenarios에 있다.
- systemd의 두 검증 예약에서 자동 백업이 성공했고 자동 생성 덤프의 별도 DB 복원과 두 테이블 내용 일치를 확인했다. 일일 예약은 설정을 확인했으며 장기 일일 실행 실적과 구분했다.
- APP 두 대의 DB·Redis 인증 성공, LB1에서 두 포트 연결 실패와 DATA UFW 차단 로그 일치를 확인했다.
- 비용 모델·의존성 출처·AI 오류 사례·PDF/MD를 포함했다. 기존 부하 결과와 사용한 캡처도 이번 묶음에 포함했다.

## 추가 검증과 예약 백업

- S1: tests/s1_verify.py를 각 LB에 복사하고 LB2 watch와 LB1 run을 함께 실행한다. check는 사전 읽기 전용 확인이다. run은 LB1의 Nginx를 정지·시작하는 시험이다. 이미 수행한 s1-r1/r2 결과를 덮어쓰지 않는다. 실행 방법은 tests/S1-README.md에 있다.
- S2: tests/run-s2-trial.ps1이 PC에서 실행한다. 실험명은 처리 APP 대수와 회차를 나타낸다. 기준 스크립트 스냅샷인 evidence/s2-verify/s2-app1-cacheon-r1를 사용하므로 원본을 같이 둔다. 70초 대기 후 부하를 수행하고 Prometheus 원본도 저장한다. 다섯 VM을 실제로 켜고 끈 비교가 아니라 Nginx 분산 대상 수 비교이다.
- 예약 백업 설치 파일과 설명은 scripts/backup-timer/에 있다. 새 DATA에서 DB 구성을 마친 뒤 sudo bash scripts/backup-timer/install.sh로 설치한다. 운영 예약은 매일 한국 시각 03:00, 설치 검증은 약 15초·135초 두 번이다. 이미 설치된 경로가 있으면 설치 스크립트가 중단한다.
- 추가 기록: evidence/s1-verify, s2-verify, backup-timer, security-verify. 보안 검증은 APP 두 대의 인증 성공과 LB1 두 연결 시도의 DATA 차단을 확인했다. 원본에 있는 구성 주소는 코드 재현과 증거 대조를 위해 보존하고 보고서의 캡처에서는 마스킹했다.
- 분석 수치·재현 코드는 analysis/에 있다. analyze_evidence.py를 실행할 때 입력은 s1-verify와 s2-verify를 포함한 evidence 디렉터리다. `python3 analysis/analyze_evidence.py evidence analysis`로 원본 수치에서 다시 계산한다. 부하를 새로 실행하지 않는다.

제출한 Keepalived 설정에는 auth_pass 블록이 없다. LB 간 상태 교환은 unicast와 check_unicast_src를 사용하며 암호화된 통신을 구현한 것은 아니다. APP DB·Redis 비밀번호는 전용 입력 스크립트로 설정하며 코드에 적지 않는다. 가상 지원자의 공개 시연 비밀번호 TestPass123!는 서비스 인프라의 비밀 값과 다르다.

## 보고서 재생성

PDF에 사용한 내용은 docs/report-content.json이며 docs/REPORT.md와 동일한 본문·표·그림을 사용한다. scripts/render_report.py는 Linux에서 Noto Serif CJK 글꼴과 Graphviz, Python ReportLab·Pillow·fonttools를 사용한다. 수정 후에는 목차와 페이지를 다시 검수해야 한다. figures 안의 기존 화면 원본은 실험을 다시 측정한 값이 아니다.

## 제출 전 확인

docs/REMAINING.md를 따른다. 정적 검사 결과 캡처를 포함했다. 실제 PowerShell에서 저장 로그를 Get-Content로 다시 표시한 화면을 발췌한 것이며 실행 당시 창의 캡처와 구분한다. 2026-12-04의 새 검사 원본과 실제 provider 잠금 파일은 포함했다. 과거 복구 타임라인 원본은 추가 권장 자료다. 과거 복구 JSON 전사본에는 TRANSCRIPT를 표시해 원본과 구별했다. 원본 추가 후 docs/SUBMISSION-MANIFEST.json을 다시 생성하거나 새 체크섬을 관리한다.

DB 덤프와 실제 tfvars·state·plan·비밀 파일은 제출하지 않는다. 시연 영상과 공개 GitHub 저장소 가산점은 이번 묶음에 포함하지 않았다. 마감 날짜는 LMS 공지를 따른다.

정적 검사 결과를 새로 남길 때는 제출 묶음을 해제하고 Windows PowerShell에서 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\verify-static-checks.ps1`를 실행한다. 이 스크립트는 설치된 Terraform·TFLint로 fmt/validate/TFLint만 검사하며 plan/apply/destroy는 실행하지 않는다. terraform init이 완료된 환경이 필요하다. 결과 요약과 종료 코드가 보이는 실제 화면을 캡처하고 IP·계정 등은 가린다. 원래 PC 프로젝트에서 실행하려면 스크립트를 그 프로젝트의 tests 폴더에 복사한다.

## 정책 검사 결과와 재현

terraform/policies/check_plan.py에 관리 SSH 원본 제한(P001), VM 루트 디스크 20GiB 상한(P002)을 구현했다. 합성 입력 테스트 17개를 통과한 뒤 KST 2026-12-04 23:14에 원래 프로젝트의 실제 전체 plan으로 두 정책을 확인했다. VM 5대·SSH 규칙 1개가 통과했고 plan·정책 종료 코드는 모두 0이었다. SSH 전체 공개와 21GiB 디스크를 넣은 JSON 사본은 각각 P001·P002로 차단됐다. 원본 및 재검산 결과는 evidence/policy/real-plan-20261204-231436-100에 있다. 실행 시점의 Terraform 파일 10개 해시는 제출 코드와 일치했다. 실제 자원 변경은 없었다. CI 또는 apply 강제 차단 연동은 구현하지 않았다. 다시 검사하려면 VPN에 연결된 PC에서 tests/run-plan-policy.ps1을 실행한다. 복원 도구의 모의 전달 테스트 2개는 별도로 통과했으며 새 실제 DB 복원 실적으로 표시하지 않는다. 자세한 실행·민감 정보 제외 범위는 terraform/policies/README.md를 따른다.

verify-scheduled-backup.sh는 사용자 소유 600 덤프의 경우 호출자 셸이 파일을 열어 postgres의 stdin으로 전달하고, postgres만 읽을 수 있는 예약 덤프는 해당 계정으로 직접 읽도록 보완했다. SHA256 불일치는 DB 생성 전에 중단한다. 보완 후 검증은 모의 명령 테스트이며 기존 실제 복원 로그를 새 스크립트 실행 증거로 바꾸어 사용하지 않는다.
