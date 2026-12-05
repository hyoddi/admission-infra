# 그림과 원본 증거 연결

모든 그림은 새로 측정한 값이나 재촬영한 화면이 아니라, 전달받은 원본 JSON/JSONL 수치로 작성한 그래프이다. 공개 그림에는 노드 별칭만 사용했으며 IP·비밀번호·키는 넣지 않았다. 원본 파일은 수정하지 않았다.

| 그림 | 파일 | 조건과 원본 | 확인하는 내용 | 제한 |
|---|---|---|---|---|
| 1 | figures/S1-failover-timeline.png / .svg | ../evidence/s1-verify/s1-r1 및 s1-r2의 lb01/requests.jsonl, events.jsonl, states.jsonl, metadata.json; lb02/states.jsonl | LB1 Nginx 중지·시작, 양쪽 VIP 보유 관측, 실제 조회 실패 | 약 1초 표본. LB2는 UTC로 시각화하고 지연 계산에는 사용하지 않음. VM 장애 아님 |
| 2 | figures/S2-p95-comparison.png / .svg | ../evidence/s2-verify/s2-app1-cacheon-r1, s2-app1-cacheon-r2, s2-app2-cacheon-r1, s2-app2-cacheon-r2 각각 summary.json 및 timeseries.json | 전체 p95와 phase:peak p95, 2,000ms 목표 비교 | p95는 회차별 계산. 전체 평균이나 모든 요청 지연을 뜻하지 않음 |
| 3 | figures/S2-cpu-comparison.png / .svg | 위 네 회차 cpu_percent.json, run.json, s2-growth.js | 같은 축에서 단독·분산 조건의 노드별 CPU 관측 | 최근 1분 평균. 5초 질의 표본. 0초는 PC의 실행 명령 시각, 회색은 명목 피크 구간 |
| 4 | figures/S2-memory-comparison.png / .svg | 위 네 회차 memory_used_percent.json 및 run.json | 가용 메모리 기준 전체 VM 메모리 사용률 비교 | 프로세스 RSS 아님. 모든 패널 세로축 0~30%. 최초·최종 표본 사이만 표시 |

`raw-manifest.json`에는 원본 파일의 SHA256이 들어 있다. `audit.json`은 원본 시계열에서 수치를 다시 계산한 결과이며, 코드나 자료를 수정할 때에는 이 분석을 다시 실행해야 한다.
