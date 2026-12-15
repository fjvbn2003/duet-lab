# 백업 두 번 사이에 생겼다가 지워진 주문도 복구할 수 있나요?

[English](sqlite.md) · [선택 기준](compare.ko.md#sqliteduet) · [시험 코드](../duet_lab/sqlite_control.py) · [macOS](../examples/sqlite.json) · [Rocky Linux](../examples/sqlite.linux.json)

운영자가 주문 2를 되찾으려 합니다. 먼저 주문 1이 있었고, 주문 3을 넣는
거래에서 주문 2를 잘못 삭제했습니다. 하나의 SQLite 데이터베이스를 WAL
모드로 열고 두 도구가 같은 변경을 보도록 했습니다.

| 순서 | 앱에 보이는 주문 | 작업 |
| --- | --- | --- |
| 1 | 1 | Litestream 복제를 확인하고 sqliteduet 첫 백업 받기 |
| 2 | 1, 2 | 새 복구 지점이 생길 때까지 기다려 Litestream의 트랜잭션 ID 기록 |
| 3 | 1, 3 | 한 거래에서 2 삭제와 3 삽입. 복제를 확인하고 둘째 백업 받기 |

복제를 멈추고 원본 디렉터리를 다른 경로로 옮겼습니다. 각 백업을 새 파일로
복원한 뒤 SQLite 무결성 검사를 실행하고 **각 파일에서 실제 주문 번호를
조회했습니다**. 두 환경에서 Litestream 0.5.20과 같은 버전의
[sqliteduet](https://github.com/fjvbn2003/sqliteduet/tree/bd1063e3334ea434763bd210501bb4c87934dc4a)을
사용했습니다. 클라이언트가 사용한 SQLite 버전은 macOS arm64에서 3.51.0,
Rocky Linux amd64에서 3.34.1이었습니다.

| 복원한 자료 | 확인한 주문 | 주문 2 복구 |
| --- | --- | --- |
| sqliteduet 첫 백업 | 1 | 불가 |
| sqliteduet 둘째 백업 | 1, 3 | 불가 |
| Litestream에서 삭제 직전 기록한 트랜잭션 ID 지정 | 1, 2 | 가능 |
| Litestream의 최신 지점 | 1, 3 | 불가 |

## 선택할 때

- 지속적으로 이력을 남기려면 [Litestream](https://litestream.io/how-it-works/)을
  검토하세요. 필요한 기간을 정하고 [트랜잭션 ID를 지정해 복원하는 연습](https://litestream.io/reference/restore/)도
  해 보세요. 이번에는 각 단계에서 변경이 [로컬 복제 저장소](https://litestream.io/guides/file/)에
  도착할 때까지 기다렸습니다. 연이어 일어나는 변경은 하나의 복구 지점에
  묶일 수 있습니다. 원격 저장소, 디스크 유실, 보관 만료, 정전은 시험하지 않았습니다.
- 수신자가 확인한 파일 단위로 보관하려면 sqliteduet을 검토하세요. 매번 새
  요청값을 발급하고 인증된 기록과 해시를 확인했습니다. 삭제 직전에 백업을
  한 번 더 받았다면 주문 2를 보존할 수 있었습니다. [요청값 대조 시험](../examples/controls.json)에서는
  이전 요청에 대해 정상적으로 발급된 백업을 거부할 수 있는지 검사합니다.
  검증에 통과했어도 필요한 주문이 있는지는 별도로 확인해야 합니다.
- 이 예에서 전체 서비스를 2단계로 되돌리면 주문 3을 잃습니다. 별도로 복원한
  데이터베이스에서 먼저 확인하세요. 업무 담당자와 누락 주문 및 연관 자료를
  대조한 다음 실서비스 반영 범위를 정하세요.

## 재현하기

Python 3.9 이상과 신뢰할 수 있는 [Litestream 실행 파일](https://github.com/benbjohnson/litestream/releases/tag/v0.5.20)을
준비합니다. 한 장비의 임시 디렉터리에서만 실험합니다. Docker는 필요하지
않습니다. `--fetch`는 지정 커밋에서 sqliteduet을 내려받아 SHA-256을
검사하고 실행합니다. 코드를 먼저 검토하고 아래의 Litestream 경로를 실제
설치 위치로 바꾸세요.

```sh
./duet-lab compare-sqlite --litestream /path/to/litestream \
  --fetch --json sqlite-observed.json
```

오프라인에서는 `--fetch` 대신 `--checkouts DIR`을 사용하고 지정 버전의
스크립트를 `DIR/sqliteduet/bin/sqliteduet`에 두세요. 결과 파일은 매번 새
경로를 사용합니다. 이번 시험은 트랜잭션 ID를 알고 있는 상황에서 로컬로
복원한 결과이며 트래픽 전환과 운영 복구 시간은 측정하지 않았습니다.
