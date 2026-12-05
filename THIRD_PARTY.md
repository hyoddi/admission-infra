# 의존성·도구 라이선스와 출처

2026-12-03 검토. Python 버전은 수집한 app/requirements.txt, 도구·서버 버전은 작업 출력 및 설치 로그를 기준으로 정리했다. 공식 프로젝트 라이선스를 확인했으며 서버에 설치된 모든 패키지의 배포 고지와 바이너리 번들 의존성까지 수집한 SBOM은 아니다. 최종 제출 전 실제 설치 아티팩트의 LICENSE·COPYRIGHT와 대조한다. 아래 링크는 라이선스 원문 또는 유지관리자의 공식 배포 페이지다.

## 애플리케이션 의존성

| 이름 | 수집된 버전 | 라이선스 | 공식 출처 |
|---|---|---|---|
| Flask | 3.1.3 | BSD-3-Clause | https://flask.palletsprojects.com/en/stable/license/ |
| Werkzeug | 3.1.9 | BSD-3-Clause | https://github.com/pallets/werkzeug/blob/main/LICENSE.txt |
| Jinja2 | 3.1.6 | BSD-3-Clause | https://github.com/pallets/jinja/blob/main/LICENSE.txt |
| MarkupSafe | 3.0.4 | BSD-3-Clause | https://markupsafe.palletsprojects.com/en/stable/license/ |
| click | 8.5.1 | BSD-3-Clause | https://github.com/pallets/click/blob/main/LICENSE.txt |
| itsdangerous | 2.2.0 | BSD-3-Clause | https://github.com/pallets/itsdangerous/blob/main/LICENSE.txt |
| blinker | 1.9.0 | MIT | https://pypi.org/project/blinker/1.9.0/ |
| gunicorn | 27.0.1 | MIT | https://github.com/benoitc/gunicorn/blob/master/LICENSE |
| psycopg | 3.3.9 | LGPL-3.0-only | https://pypi.org/project/psycopg/3.3.9/ |
| psycopg-binary | 3.3.9 | Psycopg 본체 LGPL-3.0, 번들 라이브러리 별도 확인 | https://github.com/psycopg/psycopg/blob/master/LICENSE.txt |
| redis（Python client） | 8.2.0 | MIT | https://github.com/redis/redis-py/blob/master/LICENSE |
| typing_extensions | 4.16.0 | PSF-2.0 | https://github.com/python/typing_extensions/blob/main/LICENSE |

psycopg-binary 행은 실제 wheel 안의 LGPL 조건과 번들 libpq·OpenSSL 등 별도 고지를 최종 대조해야 한다. Python Redis 클라이언트의 버전·라이선스와 Redis 서버의 버전·라이선스를 혼동하지 않는다.

## 서버·인프라·시험 도구

| 이름 | 관측 버전 | 라이선스 | 공식 출처 |
|---|---|---|---|
| Nginx | 1.24.0 (Ubuntu) | BSD-2-Clause 계열 | https://nginx.org/LICENSE |
| Keepalived | 2.2.8 | GPL-2.0 계열, 패키지의 or-later 여부 대조 | https://github.com/acassen/keepalived/blob/master/COPYING |
| PostgreSQL | 16.15 (Ubuntu) | PostgreSQL License | https://www.postgresql.org/about/licence/ |
| Redis 서버 | 7.0.15 | BSD-3-Clause | https://redis.io/legal/licenses/ |
| Prometheus | 2.45.3 | Apache-2.0 | https://github.com/prometheus/prometheus/blob/main/LICENSE |
| node_exporter | 1.7.0 | Apache-2.0 | https://github.com/prometheus/node_exporter/blob/master/LICENSE |
| Terraform CLI | 1.17.2 | BUSL-1.1, 추가 사용 허용 조건 포함 | https://github.com/hashicorp/terraform/blob/main/LICENSE |
| CloudStack provider | 0.5.0 | Apache-2.0, 설치 provider 고지 대조 | https://github.com/apache/cloudstack-terraform-provider/blob/main/LICENSE |
| TFLint | 0.66.0 | MPL-2.0 중심, 일부 Terraform 파일 BUSL-1.1 | https://github.com/terraform-linters/tflint |
| k6 | 2.4.0 | AGPL-3.0 계열 | https://github.com/grafana/k6/blob/master/LICENSE.md |

버전값은 최신 공개 버전 추정이 아니라 프로젝트의 실행·수집 기록이다. 저장소 main/master의 현재 고지만으로 특정 배포물의 모든 라이선스 조건을 확정한 것으로 쓰지 않는다. Ubuntu 배포 패키지의 정확한 고지는 /usr/share/doc/<패키지>/copyright를 확인한다. 본체가 허용적 라이선스여도 포함된 다른 라이브러리의 조건을 별도로 적용한다.

## 사용 방식과 배포 범위

이 과제는 원본 코드를 수정하지 않은 서버 패키지와 Python 라이브러리를 설치해 앱을 실행한다. k6는 로컬 부하 생성기로 사용하며 k6 바이너리나 수정한 AGPL 서비스 자체를 과제 ZIP에 넣지 않는다. Keepalived는 설치 도구로 사용하고 설정 파일만 제공한다. GPL·LGPL·AGPL 도구를 사용했다는 사실만으로 모든 자체 앱 코드의 라이선스가 자동 전환된다고 해석하지 않는다. 반대로 바이너리·수정본 재배포 시 소스·고지 의무를 무시하지 않는다.

Terraform CLI는 OSI 오픈소스와 동일하다고 단정하지 않고 BUSL 조건을 구분한다. Redis 서버 7.0 계열은 새 버전의 라이선스 변경과 구분했다. 실제 제품화나 바이너리 재배포 시 버전별 조건을 다시 검토한다.

Ubuntu·Python·systemd·OpenSSH·UFW 등 기반 OS 패키지도 사용한다. 이 목록은 전체 OS 패키지의 포괄적 라이선스 감사가 아니다. 해당 바이너리 및 패키지를 ZIP에 재배포하지 않으며, 확정 버전 목록은 실제 서버의 dpkg-query 결과로 추가할 수 있다.

## 문서 생성 도구와 이미지

보고서 PDF·도식은 문서 생성 과정에서 ReportLab·Graphviz를 사용했고, 이 도구들을 운영 서비스의 의존성으로 추가하지 않았다. 운영 화면 캡처는 본인 실습 화면을 사용하며, 공개 전 IP·키·계정을 가린다. 표지에는 직접 제공한 단국대학교 로고 원본을 사용했다. 캡처 원본을 이 문서 묶음에 포함하지 않았다.

## 문서 글꼴

PDF 본문은 Noto Serif CJK KR에서 필요한 글리프를 포함한 TrueType 변환본을 임베딩했다. Noto 글꼴은 SIL Open Font License 1.1이며 배포 고지는 docs/font-license.txt에 포함한다. 보고서의 표·캡션은 글꼴 파일을 내장해 한글 표시를 확인했다.


## 보고서의 영문·코드·수식 서체

DejaVu Fonts의 DejaVu Serif와 DejaVu Sans Mono를 부분 포함했다. Bitstream Vera Fonts와 DejaVu의 라이선스 고지는 docs/dejavu-font-license.txt에 제공한다.


## 추가 분석·문서 도구

원본 통계 재계산과 PNG/SVG 생성에 NumPy(BSD), Matplotlib(Matplotlib license), fonttools(MIT), Noto Sans CJK(OFL)를 사용했다. 보고서 생성에는 ReportLab(BSD), Pillow(HPND), PyMuPDF(AGPL-3.0 계열)와 Graphviz(EPL-1.0 계열)를 사용했다. 이 도구들은 서비스의 런타임 의존성이나 서버에 설치한 패키지라는 뜻이 아니다. 생성·분석 코드를 재실행할 때 각 프로젝트의 고지와 환경을 확인한다. Noto Serif CJK와 DejaVu 글꼴 고지는 docs에 보관했다.
