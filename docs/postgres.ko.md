# PostgreSQL은 언제 성공 응답을 보낼까요?

[English](postgres.md) · [도구 비교](compare.ko.md#pgduet) · [시험 코드](../duet_lab/postgres_control.py) · [macOS 기록](../examples/postgres.json) · [Ubuntu 기록](../examples/postgres.linux.json) · [서로 다른 호스트 기록](../examples/postgres.guests.json)

두 서버에서 같은 번호에 쓰는 경우는 [주문 52번과 53번](https://fjvbn2003.github.io/duet-lab/cases/ko/pgduet.html#two-clocks)을 보세요.
[별도 시험](validation.ko.md#pgduet-pair)에서는 B에 나중에 보낸 값이 한 번만 남았습니다.

주문 테이블은 같아도 영수증 테이블은 한쪽에만 있을 수 있습니다.
[영수증 43번의 검사 결과](https://fjvbn2003.github.io/duet-lab/cases/ko/pgduet.html#missing-receipt)에서
`verify`의 종료 코드가 0, 2, 1로 달라지는 이유를 확인하세요.
[실험에서 사용한 두 가지 초기화 방법](validation.ko.md#receipt-inventory)

[시간 초과 뒤 다섯 가지 요청](https://fjvbn2003.github.io/duet-lab/orders.html?lang=ko)을
직접 선택해 보세요. 별도 실험에서 [한쪽에서만 쓰는 예약 함수](reservations.ko.md)로
요청 ID와 주문 ID를 함께 확인합니다.

같은 PostgreSQL 16.16 이미지로 여섯 조건마다 서버 두 대를 새로 띄웠습니다.
양쪽에서 `v1`을 읽은 뒤 복제망을 끊고 A에 `v2`를 한 번만 삽입했습니다.
다른 세션으로 두 노드를 각각 읽고, 같은 두 노드의 연결을 복구한 뒤
역할과 두 행 전체를 확인했습니다. 어떤 노드도 승격하지 않았습니다.
macOS arm64, Ubuntu amd64, 서로 다른 물리 호스트의 Rocky Linux VM 두 대에서 결과가 같았습니다.

| 구성 | 단절 중 A / B | 클라이언트 응답 | 응답 직후 B 읽기 |
| --- | --- | --- | --- |
| 내장 비동기 스트리밍 | v2 / v1 | 단절 중 | v1 |
| 대기 서버 지정과 `remote_apply` | v1 / v1 | 재연결 후 | v2 |
| 같은 동기 구성에서 해당 거래만 `local` | v2 / v1 | 단절 중 | v1 |
| pgduet으로 A에서만 쓰기 | v2 / v1 | 단절 중 | v1 |
| 같은 동기 구성에서 복제 대기 취소 | v2 / v1 | 단절 중 종료 0과 경고 | v1 |
| 같은 동기 구성에서 쿼리 제한만 5초 | v1 / v1 | 재연결 후 | v2 |

**성공한 결제가 다른 노드에도 반영돼야 한다면** 단일 쓰기와
[동기식 스트리밍 복제](https://www.postgresql.org/docs/16/warm-standby.html#SYNCHRONOUS-REPLICATION)를
먼저 검토하세요. 승격은 운영자가 결정합니다. 대기 서버를 잃으면 커밋이
기다리면서 연결 풀이 소진될 수 있으므로 요청 제한과 결과 미상 거래 처리
절차도 필요합니다. 망 단절 중 양쪽에서 편집해야 하고 행마다 한 버전만 남겨도
된다면 실제 충돌 사례를 [pgduet](https://github.com/fjvbn2003/pgduet)으로
시험하세요. 앱 쓰기 권한을 한쪽에만 줘도 pgduet은 비동기로 동작합니다.

## 직접 재현하기

일회용 로컬 Docker 환경과 Python 3.9 이상, Bash가 필요합니다.
신뢰할 수 있는 저장소 사본에서 실행하세요. [버전을 고정한 소스와 이미지](../engines.lock.json)를
받아 빈 데이터베이스와 합성 데이터, 임의 계정 비밀번호, 격리된 복제 주소를
사용합니다. 운영 DB의 주소는 입력받지 않고 호스트에 포트를 공개하지 않습니다.
JSON 저장 경로는 새 파일을 지정하세요.

```sh
./duet-lab compare-postgres --json commits.json
```

처음 세 구성은 A의 [기본 백업](https://www.postgresql.org/docs/16/app-pgbasebackup.html)을
B로 받아 복구 모드로 시작했습니다. A에서 `duet_b` 한 대만 스트리밍 중인지
확인했습니다. 첫 번째 구성은 동기 대기 서버를 지정하지 않았습니다.
두 번째와 세 번째는 `synchronous_standby_names = 'FIRST 1 (duet_b)'`와
`synchronous_commit = 'remote_apply'`를 확인했습니다. 세 번째는 `v2`를
삽입한 거래의 설정만 바꾼 뒤 새 연결에서 서버 기본값이 그대로인지 확인했습니다.
네 번째 구성은 같은 테이블에 양방향 논리 복제를 설정하고 A에서만 썼습니다.

[pg_stat_activity](https://www.postgresql.org/docs/16/monitoring-stats.html)에서
진행 중인 삽입문을 정확히 찾습니다. 대기를 취소하지 않는 두 번째 실험에서는 1초 이상 간격으로
두 번 조회해 모두 `IPC` 유형의 `SyncRep` 대기 상태이고 클라이언트도 응답을
기다려야 합니다. 시간 초과나 쿼리 지연, 클라이언트 오류만으로는 통과하지
못합니다. 재연결 후 원래 요청이 재시도 없이 성공하고 직후 B에서 `v2`가
읽혀야 합니다. 기본 비동기, 거래별 local과 pgduet은 **재연결 전** 성공 응답과 B의 이전 값을
확인했습니다. 복구 직후 중복 시험 전에는 여섯 구성 모두 `v2 / v2`였습니다.

## 종료 코드는 0인데 경고가 나온 경우

다섯 번째는 두 번째와 같은 동기 구성입니다. 이번에는 A에서 **복제 대기**를 직접 취소했습니다.
앱 이름, 데이터베이스, 정확한 삽입문과 `IPC/SyncRep`으로 실험 세션 하나를
찾았습니다. 별도 세션에서 A와 B 모두 `v1`을 읽었습니다. 같은 프로세스 ID와
대기 상태를 다시 확인한 뒤 테스트 세션 하나에만
[pg_cancel_backend](https://www.postgresql.org/docs/16/functions-admin.html#FUNCTIONS-ADMIN-SIGNAL)를
호출했습니다. 외부 서버 주소나 운영 DB는 지정할 수 없습니다.

`psql`은 `INSERT 0 1`을 출력하고 종료 코드 **0**을 반환했습니다. 동시에
대기가 취소됐다는 경고와 로컬 커밋을 알리는 상세 메시지도 보냈습니다.
두 메시지를 [PostgreSQL 16.16의 `SyncRepWaitForLSN` 취소 처리](https://github.com/postgres/postgres/blob/REL_16_16/src/backend/replication/syncrep.c)와
대조했습니다. A에서는 `v2`가 보였지만 B는 여전히 `v1`이었습니다.
재시도 없이 연결만 복구하자 B에서도 `v2`가 읽혔습니다.
서버 설정은 여전히 `remote_apply`였습니다. 조용히 연결이 끊기거나 다른
단계에서 시간이 초과된 경우는 결과가 다를 수 있습니다. 두 사본이 필요하다면
드라이버의 경고를 보존하고 원래 요청이 B에 도착했는지 확인하세요.

### 같은 요청이 두 번 처리될 수 있을까요?

두 노드에서 원래 두 행을 모두 확인한 뒤 마지막 테스트 쌍에서만 세 번 더
삽입을 시도했습니다. `id`가 기본 키인 테이블에
[ON CONFLICT (id) DO NOTHING RETURNING id](https://www.postgresql.org/docs/16/sql-insert.html#SQL-ON-CONFLICT)를
사용했습니다. 키가 충돌했을 때는 원래 본문도 다시 읽었습니다.

| 복구 뒤 보낸 값 | 돌려받은 ID | 실제 저장 결과 |
| --- | --- | --- |
| ID 2, 같은 v2 | 없음 | 같은 ID와 같은 값입니다. 두 행을 유지합니다. |
| ID 2, 다른 본문 | 없음 | 원래 v2가 남습니다. 앱에서 불일치를 찾아야 합니다. |
| 새 ID 3, 같은 v2 | 3 | 세 행이 됩니다. A와 B 모두 v2를 가진 행이 두 개입니다. |

고유 키는 같은 ID의 중복만 막을 수 있습니다. 다른 ID로 들어온 요청이 같은
업무인지는 알 수 없습니다. 처음 발급한 ID를 보관하고 본문과 외부 처리 내역을
확인한 뒤 재시도를 판단하세요. 위 삽입과 읽기는 각각 별도 SQL입니다.
동시 쓰기, 결제 시스템과 메시지 발행은 이 실험에 포함되지 않습니다.
실제 장애에서는 [미확인 요청을 따로 대조](attempts.ko.md)하세요.

## 쿼리 제한을 5초로 두면 충분할까요?

[statement_timeout](https://www.postgresql.org/docs/16/runtime-config-client.html#GUC-STATEMENT-TIMEOUT)을
5,000 ms로 설정했습니다. 9초간 기다리는 `pg_sleep` 쿼리는 취소됐습니다.
같은 주 서버에 새로 연결해 삽입문을 보낼 세션에서 이 설정을 다시 확인했습니다.
복제망을 끊고 암시적 트랜잭션으로 한 번만 삽입했습니다. 첫 대기 관측에서 6초
이상 지난 뒤에도 같은 서버 프로세스는 `SyncRep` 상태였고 응답은 오지 않았습니다.

| 환경 | 대기 상태 확인 간격 | 두 번째 확인 시 A / B | 성공 응답 뒤 B |
| --- | ---: | --- | --- |
| macOS Docker | 6,229 ms | v1 / v1 | v2 |
| Ubuntu Docker | 6,109 ms | v1 / v1 | v2 |
| Rocky Linux 호스트 두 대 | 6,375 ms | v1 / v1 | v2 |

표의 시간은 두 번 확인한 사이의 간격입니다. 이때까지도 클라이언트는 대기 중이었습니다.
이후 복제망을 복구하고 경고 없이 성공 응답을 받았습니다.
[PostgreSQL 16.16의 `finish_xact_command`](https://github.com/postgres/postgres/blob/REL_16_16/src/backend/tcop/postgres.c)는
`CommitTransactionCommand`를 호출하기 전에 구문 제한 타이머를 끕니다.
이번에는 psql에서 간단한 SQL을 하나씩 실행했습니다. 사용하는 드라이버의
쿼리 프로토콜, 트랜잭션 경계와 취소 동작도 따로 확인하세요. 앱의 전체 대기 시간과
대기할 요청 수를 정하고 응답을 알기 전에 대기를 포기하면 요청 ID를 보존하세요.

## 서로 다른 호스트에서 확인한 방법

위 Docker 명령은 한 호스트에 컨테이너 두 개를 만듭니다. 별도 시험에서는 서로
다른 Kubernetes 워커에 있는 Rocky Linux 9.8 VM 두 대에서 조건별로 새
rootless Podman 쌍을 만들었습니다. SELinux는 Enforcing이었고 PostgreSQL은
WireGuard를 통해 통신했습니다. B에서 A와 교환하는 PostgreSQL 패킷만 버렸습니다.
매번 실제로 차단한 패킷 수를 확인했고 각 호스트에서는 로컬로 조회할 수 있었습니다.
차단 규칙을 지우고 원래 쌍을 확인한 다음 컨테이너와 볼륨을 정리했습니다.
[실험 기록](../examples/postgres.guests.json)에는 이미지 해시, 관측한 값과 차단한 패킷 수가
있습니다. `packet_drop_ms`에는 시험용 차단 규칙을 관리한 시간도 포함돼 있습니다.
실서비스의 장애 지속 시간을 예측하는 수치로 사용하지 마세요.

스키마 3은 `cancel_wait`에 응답과 재시도 실험을, `statement_timeout`에
실제 설정, 대조 쿼리와 관찰 간격을 저장합니다. 검증기는 네 조건의 스키마 1과
다섯 조건의 스키마 2도 읽습니다. 여섯 조건의 비교표를 만들 때는 스키마 3인
세 기록이 조회 간격을 제외한 모든 결과에서 일치해야 합니다.

## 실제 쓰기 경로 점검

- A가 연결된 대기 서버 이름과 스트리밍 상태, 동기 대상 여부를 확인하고
  B가 복구 모드인지 확인하세요. 풀이나 세션을 초기화한 **실제 앱 거래 안에서**
  [커밋 설정](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT)을
  확인하세요. 동기 대기 서버가 없을 때 `on`은 로컬 디스크 기록까지만 기다립니다.
  대기 서버가 있어도 원격 디스크 기록과 쿼리에서 읽을 수 있는 시점은 다릅니다.
- 응답이 끊긴 요청은 ID를 보존하고 다시 처리하기 전에 커밋 여부를 조사하세요.
  응답만으로 결과를 알 수 없습니다. [독립적인 성공 기록](reconciliation.ko.md)과도 대조하세요.
- 복구 시 기존 서버의 쓰기를 외부에서 차단하고 백업, 로그, 업무 기록을
  확인한 뒤 운영자가 역할 변경을 결정합니다.

이 시험은 한 건의 삽입에 대해 망 단절 중
언제 응답하고 무엇이 보이는지 확인했습니다. 충돌이나 전원 장애 후의 내구성,
처리량, 최대 지연, 장애 시 진행 중인 거래 전체와 전환 관리자는 평가하지 않았습니다.
