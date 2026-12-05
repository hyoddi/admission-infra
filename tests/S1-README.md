# S1 장애 시각·실제 조회·VIP 관측 보강

기존 모의 대학 합격자 조회 환경을 위한 측정 도구다. 기존 앱·DB·Nginx·Keepalived 설정 파일을 수정하지 않는다. `check`는 읽기 전용이며, `watch`는 LB2의 상태만 관측한다. `run`은 기존 LB1의 Nginx 서비스를 한 번 정지한 뒤 시작한다. 실제 VM 전원 차단 시험은 아니다.

이 묶음은 새 실험의 실행 준비물이다. 로컬 테스트를 실제 클라우드 실험 결과로 표시하지 않는다. 보고서 PDF는 이번 작업에서 수정하지 않았다.

## 무엇을 새로 남기는가

- 장애 정지 명령 요청/완료 시각, 복구 시작 명령 요청/완료 시각.
- 같은 LB1의 monotonic 타이머로 측정한 장애 명령부터 최초 정상 결과 조회까지의 관측 시간.
- LB1에서 VIP가 사라졌다가 돌아오는 관측 시각, 별도 LB2 관측 파일의 VIP 보유 변화.
- `/readyz`와 올바른 가상 지원자 결과 조회 POST를 구분한 요청별 실제 시작/완료 시각·시간·HTTP 상태·응답 APP·캐시 상태.
- 정상/장애/복구 구간별 분자·분모·p95, 생성하지 못한 probe 수.
- 시험 전에 정한 목표: 최초 정상 조회 관측 10초 이하, LB1 재시작 요청 후 VIP 복귀 관측 20초 이하. 이 목표는 새 시험용이며 과거 실험의 사전 목표로 소급하지 않는다.

`metadata.json`에 시험 조건과 코드 SHA-256을 먼저 기록한다. 결과 파일은 덮어쓰지 않으므로 회차마다 `s1-r1`, `s1-r2`, `s1-r3`처럼 다른 label을 사용한다.

## 1. 먼저 상태만 확인

파일을 다운로드한 **Windows PowerShell**에서 실행한다. VPN이 연결돼 있어야 한다.

```powershell
scp -P 2210 "$env:USERPROFILE\Downloads\s1_verify.py" ubuntu@10.0.1.92:/home/ubuntu/
ssh -p 2210 ubuntu@10.0.1.92
```

이후 **LB1 Ubuntu SSH 창**에서 실행한다.

```bash
python3 ~/s1_verify.py check
```

`all_passed: true`인지 확인한다. 이 명령은 Nginx를 정지하거나 설정을 변경하지 않는다. LB1이 VIP를 갖고 있어야 하며 두 APP·LB2·VIP의 준비 상태와 실제 조회가 성공해야 한다. 실패하면 상태부터 확인하고 실제 장애 시험을 진행하지 않는다. 공개 시연용 가상 지원자 `20260001`과 기존 `TestPass123!`을 사용하며 실제 DB·Redis 비밀번호는 입력하거나 저장하지 않는다.

## 2. 실제 한 회차 실행

### LB2 관측 준비

새 **Windows PowerShell 창**에서 같은 파일을 LB2로 올리고 접속한다.

```powershell
scp -P 2211 "$env:USERPROFILE\Downloads\s1_verify.py" ubuntu@10.0.1.92:/home/ubuntu/
ssh -p 2211 ubuntu@10.0.1.92
```

**LB2 Ubuntu 창**에서 읽기 전용 관측을 백그라운드로 시작한다.

```bash
nohup python3 ~/s1_verify.py watch --label s1-r1 > ~/s1-r1-watch-console.txt 2>&1 < /dev/null &
```

`~/s1-r1-watch-console.txt`에 `LB2 observer READY`가 나오는지 확인하고 약 30초 안에 LB1 시험을 시작한다. LB2 관측은 180초 뒤 종료되며 서비스를 변경하지 않는다.

### LB1 장애 주입과 자동 복구

**LB1 Ubuntu 창**에서 실행한다.

```bash
sudo -v
python3 ~/s1_verify.py run --label s1-r1
```

새 회차는 약 2분이다. 시작 뒤 20초에 Nginx를 정지하고 60초에 시작한다. 정지 전에 독립적인 systemd 복구 타이머가 실제 활성화됐는지 확인한다. 타이머를 확인하지 못하면 서비스를 정지하지 않는다. 정상 실행이나 Ctrl+C 종료 시에도 Nginx 시작을 시도한다. Python이 강제로 종료돼 정리 코드가 실행되지 않더라도 복구 타이머는 활성화 시점에서 약 70초 뒤 Nginx 시작을 시도한다. 타이머는 시작 명령의 성공을 보장하는 장치가 아니므로 마지막 서비스·VIP 상태를 확인한다.

시험 중 `stop_requested`, `stop_confirmed`, `start_requested`, `start_confirmed`가 출력된다. 최종 summary의 `experiment_completed`, `final_nginx_active`, `final_lb01_owns_vip`와 두 목표의 판정은 서로 다른 항목이다. 시험을 끝냈다고 지연 목표까지 통과한 것은 아니다. 복구 문제가 있으면 LB1에서 `sudo systemctl start nginx`로 현재 상태를 먼저 복구한다.

## 3. 결과 파일

각 서버에서 아래 경로에 저장한다. 비밀번호·HTTP 전체 본문·실제 주소는 결과에 쓰지 않는다. 응답 APP는 `app01`, `app02`, VIP는 역할 별칭으로 기록한다.

```text
~/project-evidence/s1/s1-r1/lb01/
  metadata.json
  preflight.json
  requests.jsonl
  events.jsonl
  states.jsonl
  summary.json
~/project-evidence/s1/s1-r1/lb02/
  metadata.json
  states.jsonl
  summary.json
```

LB2 관측이 끝나 `summary.json`이 생긴 뒤 **Windows PowerShell**에서 내려받는다.

```powershell
$trial = "$env:USERPROFILE\project\evidence\s1-verify\s1-r1"
New-Item -ItemType Directory -Force $trial | Out-Null
scp -P 2210 -r ubuntu@10.0.1.92:/home/ubuntu/project-evidence/s1/s1-r1/lb01 $trial
scp -P 2211 -r ubuntu@10.0.1.92:/home/ubuntu/project-evidence/s1/s1-r1/lb02 $trial
```

원본은 그대로 보관한다. 다른 회차는 모든 명령의 `s1-r1`을 `s1-r2` 등으로 맞춘다. 각 회차 사이에 `check`로 기존 상태가 돌아왔는지 확인한다.

## 해석 범위

이 시험의 요청 발생 위치는 LB1이다. Nginx 프로세스만 정지하므로 측정 프로그램과 네트워크는 살아 있다. LB1 VM 자체를 끄는 시험에 이 관측 위치를 그대로 사용하면 안 된다.

최초 정상 조회는 정지 명령이 완료된 뒤 새로 보낸 요청이 정상 결과를 반환한 완료 시점이다. 장애 전에 시작한 요청이나 Nginx 재시작 뒤 완료된 요청을 장애 중 복구 증거로 세지 않는다. `/readyz` 성공과 실제 조회 성공은 별도로 집계한다. 정상 조회가 관측되지 않았다면 0초로 표시하지 않고 null과 목표 미달로 남긴다.

물리적인 Nginx 정지 순간은 정지 명령 요청과 완료 사이에 있다. HTTP·VIP 관측은 명목상 1초 간격이고 명령·요청 처리 시간의 영향을 받는다. 따라서 표시되는 소수점이 그만큼의 고장 검출 정확도를 뜻하지 않는다. LB1 기준 시간과 LB2 기준 시간을 빼서 지연을 계산하지 않는다. LB2의 NTP 상태와 UTC 타임라인은 VIP 소유 변화를 대조하는 보조 증거이며 주 시간 측정은 같은 LB1의 monotonic 타이머를 사용한다.

이 값은 전체 서비스 재해 복구 RTO, VM 전원 손실 복구 시간, 월간 가용률이나 최대 RPS가 아니다. 실제 장애 중 발생한 연결 실패도 그대로 보존한다.

## 로컬 검증

```bash
python3 -m unittest discover -s tests -v
```

가짜 systemd 조작 객체와 로컬 임시 HTTP 서버로 검사한다. 실제 systemctl stop/start, CloudStack API, DB 변경을 수행하는 테스트는 없다. 복구 타이머 확인 실패 시 정지 금지, 불확실한 정지 후 복구 시도, 복구 실패 시 타이머 유지, 잘못된 호스트 차단, 파일 덮어쓰기 차단, 잘못된 응답·리다이렉트 거부, 장애 전 진행 중 요청의 복구 시간 제외 등을 확인한다.
