# 그림과 원본 증거 연결

초기 잘린 메모리 캡처는 제외했다. 정적 검사 그림은 실행 로그 원본과 대조한 실제 Get-Content 표시 화면을 발췌했다.

## 그림 1

그림 1. 실제 시험 환경의 구성도. PC는 VPN과 LB2의 SSH 터널을 통해 VIP에 접근한다. 실선은 기본 요청 경로, 점선은 대기 LB의 경로다. IP 주소는 역할 이름으로 표시했다.

파일: figures/architecture.png

생성 근거: docs/figures/architecture.dot; project app/config and documented deployment

## 그림 2

그림 2. 수험번호와 조회 비밀번호로 가상 지원자의 결과를 조회한 화면. 컴퓨터공학과 합격 결과가 표시된다. 브라우저와 개인 정보 영역은 제외했다.

파일: figures/F01-service.png

원본: image(20261202-114524).webp

처리: 원본 발췌 및 문서 영구 가림 처리. 측정값·그래프 선 재작성 없음.

원본 SHA256: 4918a41e913f45b15e20c3a0701f71616bbe637c892e218c86d6617b14798fa6

## 그림 3

그림 3. 조회 처리 흐름. 인증을 통과한 뒤 결과 캐시를 확인하고, 미적중·캐시 미사용·캐시 오류 시 DB에서 결과를 읽는다.

파일: figures/request-flow.png

생성 근거: docs/figures/request-flow.dot; project app/config and documented deployment

## 그림 4

그림 4. KST 2026-12-04 13:12:41의 저장된 검사 로그를 PowerShell의 Get-Content로 다시 표시한 화면. Terraform 1.17.2·TFLint 0.66.0과 fmt·validate·TFLint 종료 코드 0이 확인된다. 계정·경로가 있는 명령 부분과 빈 영역은 제외했다.

파일: figures/static-checks-log-display.png

원본: image(20261204-042238).webp

처리: 원본 픽셀을 직사각형으로 발췌. 계정·경로 명령행과 하단 여백 제외. 결과 글자나 수치 재작성 없음.

원본 SHA256: 1a8eb22d3e56bc7384153a7cfe2aed24576954dcca6f377247ba1b5f54adeb36

대조 로그: evidence/terraform/final-static-checks-20261204-131241.txt

## 그림 5

그림 5. 배포와 확인 순서. Terraform이 인프라를 만들고, DATA→APP→LB 순서로 프로그램을 설치한 뒤 서비스와 전체 plan을 확인했다. 비밀번호 입력과 라우터 정보 확인은 수동 단계다.

파일: figures/deployment.png

생성 근거: docs/figures/deployment.dot; project app/config and documented deployment

## 그림 6

그림 6. 기존 프로젝트 VM 다섯 대의 Destroyed 상태. 이 단계 뒤 잔존 VM을 완전히 정리하고 네트워크를 삭제했다.

파일: figures/F02-vms-destroyed.png

원본: image(20261203-070250).webp

처리: 원본의 VM 이름·상태 영역 발췌. 요청에 따라 VM 이름의 학번 32223745는 가리지 않음. IP 주소 열은 발췌 범위 밖으로 제외. 상태·이름 수정 없음.

원본 SHA256: 765e5f99a88567bd0a73d31a7d4ae36aa1a889695baa6e93eb0229c706ad3ebc

## 그림 7

그림 7. 새로 생성한 LB·APP·DATA 다섯 대의 Running 상태. 새 자원 생성 로그와 최종 plan으로 재구축을 함께 확인했다.

파일: figures/F03-vms-running.png

원본: image(20261203-075817).webp

처리: 원본의 VM 이름·상태 영역 발췌. 요청에 따라 VM 이름의 학번 32223745는 가리지 않음. IP 주소 열은 발췌 범위 밖으로 제외. 상태·이름 수정 없음.

원본 SHA256: 954a741912f006253243bfe33b720fa0625a2fa44220ce5e99a5a27824e459d0

## 그림 8

그림 8. 캐시 ON·초당 10회·VU 50의 CPU 비교. 주황은 APP1, 초록은 APP2이며 세로축은 CPU 사용률(%)이다. 왼쪽은 APP1만 처리해 약 90%까지 오른 시험, 오른쪽은 두 APP가 함께 처리해 각각 약 70%를 기록한 시험이다. 같은 15분 범위에 두 실행이 표시된다. 두 실행의 p95는 각각 3,372.84ms와 277.35ms다.

파일: figures/app1-vs-app2-cacheon-10rps-vu50-cpu.png

원본: {68AA4B90-460B-4743-AAB7-B397224EAC02}.webp

처리: 사용자가 제공한 원본 전체를 PNG로 변환. 15분 축·범례·두 언덕 모두 보존. 측정값·선 재작성 없음.

원본 SHA256: aafd98307290dc2fdecde1b34a33d850a5933d739ca50a2ff8534f62fa0fe7b8

## 그림 9

그림 9. APP 한 대·캐시 OFF. APP1의 15:37:53 UTC 표본은 88.65%이고 실행 p95는 3,271.95ms다.

파일: figures/F07-cpu-single-off.png

원본: {0D47A3AA-0B47-45EF-9440-771AEAF05088}.webp

처리: 원본 발췌 및 문서 영구 가림 처리. 측정값·그래프 선 재작성 없음.

원본 SHA256: 2211079ffa1802ac7a53863bc6345a79cacb78e78b21ac94c3066c8ee501b650

## 그림 10

그림 10. APP 두 대·캐시 OFF. APP2의 15:32:37 UTC 표본은 71.60%이고 실행 p95는 303.90ms다. 각 툴팁은 한 시점의 값이다.

파일: figures/F08-cpu-double-off.png

원본: {1F4DDF80-4C18-42E9-856D-84FF484024A7}.webp

처리: 원본 발췌 및 문서 영구 가림 처리. 측정값·그래프 선 재작성 없음.

원본 SHA256: b62d22331fc5252818000bd56a6c2ba3177ea3757fd9d14a69a6216e5f9d8c1e

## 그림 11

그림 11. S1 장애 대응 흐름. Nginx 중지·시작과 응답을 LB1에서 기록하고, LB2는 별도로 VIP 보유 여부를 관측했다.

파일: figures/incident.png

생성 근거: docs/figures/incident.dot; project app/config and documented deployment

## 그림 12

그림 12. S1 두 차례의 VIP 보유 관측과 조회 성공·실패. 2차에는 원복 시점 부근에도 조회 실패 한 건이 기록됐다.

파일: figures/S1-failover-timeline.png

생성 근거: evidence/s1-verify/*/lb01/{metadata,requests,events,states}.json*; lb02/states.jsonl

## 그림 13

그림 13. S2 전체·피크 p95와 2,000ms 목표 비교. 네 회차 각각 995건, 피크 600건의 원본 시계열에서 계산했다.

파일: figures/S2-p95-comparison.png

생성 근거: evidence/s2-verify/*/{summary,timeseries,cpu_percent,memory_used_percent,run}.json; analysis/analyze_evidence.py

## 그림 14

그림 14. S2 CPU 비교. 모든 패널에 같은 축을 적용했다. 실제 수집값만 연결했으며 추가 평활화는 적용하지 않았다. 회색은 실행 명령 시각 기준 명목 피크 구간이다.

파일: figures/S2-cpu-comparison.png

생성 근거: evidence/s2-verify/*/{summary,timeseries,cpu_percent,memory_used_percent,run}.json; analysis/analyze_evidence.py

## 그림 15

그림 15. S2 메모리 비교. 모든 패널의 세로축은 0~30%이며 두 APP는 전체 관측에서 약 21.90~23.33% 범위였다. 사용하지 않는 APP2도 VM과 서비스가 켜져 있어 기본 사용량이 남아 있다.

파일: figures/S2-memory-comparison.png

생성 근거: evidence/s2-verify/*/{summary,timeseries,cpu_percent,memory_used_percent,run}.json; analysis/analyze_evidence.py
