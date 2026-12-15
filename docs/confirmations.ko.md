# B가 받았다는 응답에서 어디까지 알 수 있을까요?

[English](confirmations.md) · [MariaDB 비교](compare.ko.md#mariaduet) · [Valkey 비교](compare.ko.md#valkeyduet) · [실험 코드](../duet_lab/confirmations.py)

서비스 서버는 두 대입니다. A에서만 새 요청을 한 번씩 보냈습니다.
MariaDB의 반동기 복제에서는 **B가 수신을 확인한 행을 아직 읽을 수 없었습니다.**
Valkey에서는 **B에서 값을 읽어도 B의 AOF 동기화를 확인할 수 없는 경우가 있었습니다.**
두 결과는 앱의 성공 조건을 정할 때 구분해야 합니다.

## MariaDB 11.8.10에서 수신과 반영을 구분하기

`mariaduet`의 GTID 복제 쌍을 일회용으로 만듭니다. 이 실험에서만 A에서 B 방향으로
[MariaDB 반동기 복제](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication)를
활성화합니다. 기본 설치가 이 정책을 적용하지는 않습니다. A의 대기 지점은
`AFTER_COMMIT`, 시간 제한은 2초입니다. B에서 `sync_relay_log=1`과 `read_only=ON`을
확인합니다. 쓰기마다 같은 세션에서 `@@last_gtid`를 받고 B에서 그 위치를 기다린 뒤
실제 ID와 본문을 각각 읽습니다.

| 조작 | A에 쓴 행 | 반동기 상태 | 수신 확인 누계 / 미확인 누계 | B의 GTID 대기 결과 | B에서 읽은 행 |
| --- | --- | --- | --- | --- | --- |
| 정상 | v1 | ON | 1 / 0 | 0 | v1 |
| B의 SQL 반영만 정지 | v2 | ON | 2 / 0 | -1 | v1 |
| SQL 반영 재개 | 추가 없음 | ON | 2 / 0 | 0 | v1~v2 |
| 복제망 단절 | v3 | OFF | 2 / 1 | -1 | v1~v2 |
| 계속 단절 | v4 | OFF | 2 / 2 | -1 | v1~v2 |
| 연결 복구 | 추가 없음 | ON | 2 / 2 | 0 | v1~v4 |
| 새 요청 | v5 | ON | 3 / 2 | 0 | v1~v5 |

수신 수치는 A의 [Rpl_semi_sync_master_yes_tx와 no_tx](https://mariadb.com/docs/server/ha-and-performance/optimization-and-tuning/system-variables/semisynchronous-replication-plugin-status-variables)입니다.
동시에 다른 쓰기가 있는 서버에서 이 전역 누계로 특정 요청을 증명할 수는 없습니다.
[MASTER_GTID_WAIT](https://mariadb.com/docs/server/reference/sql-functions/secondary-functions/miscellaneous-functions/master_gtid_wait)는
지정한 위치에 도달하면 0, 시간을 넘기면 -1을 반환합니다. 반영을 멈췄거나 연결을
끊은 동안에는 이 확인을 250ms로 제한했습니다. 반동기 복제가 수신 확인을 기다리는
2초와는 서로 다른 설정입니다.

B의 SQL 작업을 멈춰도 수신 작업은 릴레이 로그를 기록합니다. 이때 A가 v2의
수신 확인을 받아도 B에서는 v1만 읽혔습니다. 이후 복제망을 끊자 v3의 수신 확인을
기다리던 A가 비동기로 전환됐습니다. v4를 더 빨리 받았어도 B는 두 행 모두 없었습니다.
연결을 복구하자 재시도 없이 두 행이 도착했습니다.

## Valkey 9.2.2에서 복제와 AOF 기록을 구분하기

한 연결에서 `SET`, `WAIT`, `WAITAOF`를 순서대로 실행했습니다. 첫 번째 쌍에서는 두 노드 모두
AOF를 켜고 `appendfsync everysec`를 사용했습니다. 네 번째 행은 B만 RDB 방식으로 띄운 새 쌍입니다.

| 조건 | SET | WAIT가 확인한 복제본 수 | WAITAOF의 A / B 확인 수 | B에서 즉시 읽은 해당 키 |
| --- | --- | --- | --- | --- |
| 양쪽 AOF | OK | 1 | 1 / 1 | v1 |
| 복제망 단절 | OK | 0 | 1 / 0 | 없음 |
| 복구와 v2 확인 후 새 요청 | OK | 1 | 1 / 1 | v3 |
| 별도 쌍, B는 RDB | OK | 1 | 1 / 0 | v1 |

[WAIT](https://valkey.io/commands/wait/)로 복제본 한 대를 기다렸습니다.
시간 제한은 단절 중 500ms, 나머지는 5초입니다.
[WAITAOF 1 1 5000](https://valkey.io/commands/waitaof/)은 최대 5초 동안 쓰기 노드와
복제본 각각의 AOF 동기화 확인을 기다립니다. 앱이 양쪽 AOF 확인을 요구한다면
반환된 숫자를 둘 다 검사해야 합니다. RDB 전용 B에서는 값이 읽혀도 B의 AOF 확인은
오지 않습니다. 여기서는 RDB 스냅샷의 저장 여부를 측정하지 않았습니다.

## 환경별로 달라진 값

| 원자료 | MariaDB 단절 후 첫 쓰기 / 다음 쓰기 | 복구 후 처음 관찰한 정상 상태의 Valkey 지연 | 그 직후 B에서 v2 조회 |
| --- | --- | --- | --- |
| [macOS · Docker](../examples/confirmations.json) | 2,119 / 90ms | 148바이트 | 없음 |
| [Ubuntu · Docker](../examples/confirmations.linux.json) | 2,080 / 122ms | 148바이트 | 없음 |
| [다른 호스트의 Rocky Linux VM 두 대 · rootless Podman](../examples/confirmations.guests.json) | 2,258 / 423ms | 148바이트 | v2 |

각 수치는 한 번의 관측입니다. 쓰기 명령 시간에는 클라이언트 시작과 GTID 조회,
VM 실험에서는 SSH 왕복도 들어갑니다. 지연 시간 보장이나 처리량 비교에는 사용할 수 없습니다.
Valkey의 기본 상태 검사에는 지연 상한이 없습니다. 상태 확인과 키 조회는 서로 다른
시점입니다. 세 환경 모두 결국 B에 v2가 들어왔습니다. 별도 [지연 기준](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/docs/operations.ko.md)을
정하더라도 요청별 대조가 필요합니다.

## 직접 확인하기

```sh
# 서버와 네트워크 없이 세 기록을 대조합니다.
python3 -m duet_lab.confirmations

# 로컬 Docker에서 두 노드씩 세 쌍을 차례로 만들고 제거합니다.
python3 -m duet_lab.confirmations --record new-confirmations.json
```

실험 명령은 로컬 Docker 소켓과 새 출력 경로를 요구합니다. 고정한 이미지와 도구를
내려받습니다. [검증한 도구 묶음](bundle.ko.md)과 미리 받은 이미지만 사용하려면
`--bundle-dir DIR --expect-sha256 SHA256`을 추가하세요. VM 실험은 같은 조작을
WireGuard로 연결한 두 호스트에서 실행했습니다. 위 명령은 Docker 실험만 재현합니다.

세 쌍 모두 자동 승격, 고객 트래픽 전환, 쓰기 재전송 없이 시험했습니다. 실제 전원 손실,
디스크 자체의 내구성이나 다른 버전까지 입증하지는 않습니다. 성공 조건을 충족하지 못한
요청은 [결과 미확인으로 기록](attempts.ko.md)하고 재시도 전에 원래 요청과 저장 결과를
확인하세요. 장애 때는 [운영자 복구 절차](manual.ko.md)를 따릅니다.
