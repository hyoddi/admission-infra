# 프로젝트 DB 예약 백업

대상은 `project-data01-32223745`의 `project_db`이다. 기존 수동 백업 스크립트와 백업 파일은 그대로 두고 별도의 서비스와 디렉터리를 설치한다.

## 실행 방식

- `project-db-backup.service`: postgres OS 계정이 로컬 소켓으로 pg_dump를 실행한다. 운영자가 비밀번호를 입력하는 sudo와 DB 비밀번호 파일이 필요하지 않다. 서비스는 종료 후 inactive가 되는 oneshot이며 반복 예약을 막는 RemainAfterExit 설정을 사용하지 않는다.
- `project-db-backup.timer`: 매일 한국 시각 03:00, 즉 UTC 18:00에 실행한다. Persistent=true는 타이머가 비활성 상태였던 동안 놓친 일정을 다시 활성화할 때 한 번 보완하도록 한다. 재부팅 중의 즉시 백업이나 고정 RPO를 보장하는 설정은 아니다.
- `project-db-backup-check.timer`: 시작 후 약 15초와 135초에 같은 백업 서비스를 자동 실행하는 검증용 타이머이다. 두 개의 기한만 지정하고 반복 주기는 설정하지 않았으며 부팅 시 자동 시작 대상으로도 등록하지 않는다. 두 실행의 실제 시간 차이는 생성 기록으로 확인해야 한다.

검증용 두 번의 실행을 확인해도 매일 03:00의 장기간 운영 실적을 확인한 것은 아니다. 보고서에는 검증 예약의 실제 실행 기록과 일일 운영 예약 설정을 구분한다.

## 백업 파일

`/var/backups/project-db-scheduled` 디렉터리는 postgres 소유, 0700이다. 백업 본문과 SHA256, 실행 메타데이터는 0600으로 생성된다. 실행 파일과 unit은 root가 소유한다.

임시 파일에 custom 형식으로 덤프한 다음 archive 목록 검사가 성공해야 `.dump`로 이동한다. 실패한 덤프를 완료 파일로 표시하지 않는다. checksum과 `.dump.json`을 생성한 뒤에만 journal에 BACKUP_OK를 기록한다. flock으로 중복 실행을 막는다.

archive 목록 검사와 checksum은 실제 복원 성공을 대신하지 않는다. 자동 생성된 백업 하나를 별도 훈련 DB에 복원하여 원래 1,003건과 대표 결과 등을 확인하는 단계를 이어서 수행한다. 전체 서비스 RTO를 이 작업 시간으로 표시하지 않는다.

새 예약 백업에는 자동 보관 기간 삭제와 자동 원격 복사를 포함하지 않았다. 별도 백업 파일의 외부 보관 여부를 함께 관리해야 하며, 이 DATA VM 안의 파일만으로 VM 전체 손실에 대응할 수는 없다.

## 설치

Windows에서 ZIP을 DATA VM으로 전송하고 DATA VM에서 압축을 푼다.

```bash
python3 -m zipfile -e ~/project-backup-timer.zip ~/project-backup-timer
sudo bash ~/project-backup-timer/install.sh
```

설치 프로그램은 대상 호스트와 DB 접속을 먼저 확인한다. 설치할 경로가 이미 존재하면 덮어쓰지 않고 중단한다. 오류가 나면 출력된 단계에서 멈추고, 기존 파일을 임의 삭제하거나 같은 설치를 강제로 덮어쓰지 않는다. 설치 시작 전 DB 접속 검사는 읽기 전용 SELECT 1이다.

설치가 성공하면 검증 타이머가 시작된다. 처음 실행 후 두 번째 실행까지 약 2분이 필요하다. 백업 서비스 자체를 수동 start하여 검증용 자동 실행과 섞지 않는다.

```bash
sudo journalctl -u project-db-backup.service --no-pager -o short-iso-precise
sudo ls -lh /var/backups/project-db-scheduled
systemctl list-timers --all --no-pager 'project-db-backup*.timer'
```

실제 설치·두 번의 실행·별도 DB 복원은 DATA VM에서 확인해야 하며, 로컬의 정적 검사는 이를 대체하지 않는다.

## 참고 문서

여러 타이머 표현식의 결합, OnActiveSec, OnCalendar, Persistent의 의미는 systemd 공식 문서에 따른다.

https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html
