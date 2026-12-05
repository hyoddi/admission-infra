# 접근 제어 검증

APP1·APP2는 기존 db.pgpass로 project_app 인증 후 SELECT COUNT(*)를 실행하고 .redis-password로 Redis PING을 실행했다. LB1은 로컬 주소로 bind한 IPv4 TCP 소켓으로 DATA의 5432·6379에 각 한 번 3초 제한 연결을 시도했다. 전후 APP1 /readyz를 조회해 DB 준비 상태가 정상인지 확인했다. DATA의 journalctl -k 출력에서 UFW BLOCK의 source/destination 주소와 두 포트 조합을 대조했다.

전체 원본은 evidence/security-verify에 있다. LB1 자체 UFW는 inactive였다. DATA는 incoming deny, DB/Redis는 두 APP 원본만 허용했고 applicants 테이블 권한은 SELECT만 true였다. 두 연결 시도에 SYN 재전송을 포함한 차단 로그 여섯 줄이 있으나 독립 테스트 여섯 건으로 세지 않았다. LB2·모든 주소·모든 프로토콜을 시험한 결과는 아니다.

검사에 사용한 인라인 Python을 실행 파일로 정리한 코드는 tests/security-verify.py다. 원본 증거가 이 정리본을 실행해 생성됐다는 뜻은 아니다. APP에서는 ~/project/.venv/bin/python으로 allow 모드, LB1에서는 python3으로 deny 모드를 사용한다. 실행 시 데이터 조회와 두 TCP 연결 시도만 수행한다.
