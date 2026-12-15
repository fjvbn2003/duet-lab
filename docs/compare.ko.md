# Duet이 필요한 경우와 기존 도구가 나은 경우

[English](compare.md) · [대화형 비교표](https://fjvbn2003.github.io/duet-lab/compare.html?lang=ko) · [복구 훈련](manual.ko.md)

A 장애 후 어떤 결정을 내릴지부터 정하세요. 모든 도구는 서비스 노드 두 대를 전제로 하며 자동으로 승격하지 않습니다. 기존 쓰기 서버를 격리하고 누락된 쓰기를 대조하기 전에는 B를 클라이언트에 열지 마세요.

대조 시험은 관찰 결과에 명시한 기능만 비교했습니다. 나머지 대안은 링크한 공식 자료로 확인했습니다. 엔진별 실험은 같은 Duet 구성에서 설정이나 단계별 결과를 비교했습니다. 어떤 시험도 서비스 수준이나 무손실을 보장하거나 제품의 속도 순위를 정하지 않습니다.

[사본 6개가 일치해도 성공한 쓰기 6건이 빠졌습니다.](copies.ko.md) 수동 복구 전후에 사본 검증과 앱 장부 대조가 각각 무엇을 확인했는지 비교하세요.

| 프로젝트 | 기존 방식이 유리한 요구 | Duet이 유리한 요구 |
| --- | --- | --- |
| [pgduet](#pgduet) | 모든 차감 내역이 남아야 함 | 한쪽 수정만 남아도 됨 |
| [mariaduet](#mariaduet) | 과반수 없이는 쓰기 중단 | 엇갈린 행을 직접 보고 남길 사본 결정 |
| [valkeyduet](#valkeyduet) | 장애가 나면 클라이언트가 자동 전환 | 모든 승격을 운영자가 승인 |
| [clickduet](#clickduet) | 두 복제본에 기록된 뒤 성공 | B가 없어도 A에서 쓰기 허용 |
| [etcdduet](#etcdduet) | 투표자 한 대가 꺼져도 쓰기 지속 | B 장애 때 A만 계속 쓰면 됨 |
| [weedduet](#weedduet) | 두 번째 사본을 쓸 수 없으면 업로드 중단 | 한쪽에서 계속 받고 나중에 대조 |
| [sqliteduet](#sqliteduet) | 여러 시점 중 골라서 복구 | B가 요청한 한 사본만 수락 |
| [couchduet](#couchduet) | 변경과 삭제를 계속 전파 | B의 사본을 남기고 충돌부터 검토 |
| [natsduet](#natsduet) | 읽기 전용 스트림을 계속 동기화 | 앞부분을 전부 대조한 뒤 이어 쓰기 |
| [s3duet](#s3duet) | 변경 가능한 미러나 자동 복제 | 기존 보관 객체는 덮어쓰지 않음 |
| [ociduet](#ociduet) | 여러 태그와 관련 아티팩트 복사 | 승인한 이미지 하나를 다이제스트로 복구 |
| [gitduet](#gitduet) | 삭제와 강제 갱신도 그대로 반영 | 대상 이력을 보존하고 재작성 차단 |

## pgduet

**망이 끊겼을 때 같은 행을 두 곳에서 수정해도 될까요?**

- **Logical & streaming replication · Patroni**  모든 차감 내역이 대기 서버에도 기록돼야 한다면 단일 주 서버와 동기식 스트리밍 복제를 우선 검토하세요. 대기 서버를 잃으면 커밋이 기다릴 수 있습니다. Patroni는 분산 설정 저장소를 이용해 장애 전환을 조율합니다.
- **pgduet**  연결이 끊겨도 양쪽에서 편집해야 하고 행마다 한쪽 버전만 남겨도 된다면 양방향 논리 복제가 유용합니다. pgduet은 밀려난 행을 검토용으로 남기고 운영자가 앱 쓰기 권한을 한쪽에만 줬는지 검사합니다.
- **대가와 한계**  같은 행에서 각자 다른 열을 수정해도 한쪽 변경 전체가 사라질 수 있습니다. 충돌 기록만으로 업무 의도를 복원할 수는 없습니다. 결제, 재고 차감, 중복 없는 자원 배정에는 권하지 않습니다.

**직접 확인할 사항**

- 단일 쓰기 서버와 동기식 스트리밍 복제를 사용하세요. 앱의 트랜잭션에서 synchronous_commit을 확인하고 B 연결이 끊겼을 때 커밋 대기를 관찰하세요.
- pgduet으로 같은 행의 서로 다른 열을 양쪽에서 고쳐 보세요. 어느 한 행 전체를 택해도 업무상 문제가 없는지 확인하세요.

**종료 코드가 0이면 B에서도 새 행이 읽힐까요?**

B의 연결을 끊고 A에 v2를 한 번 썼습니다. 대기 서버를 지정한 remote_apply에서는 B의 반영을 기다렸습니다. 하지만 거래별 설정을 바꾸거나 복제 대기를 취소하면 결과가 달라졌습니다. 대기를 취소하자 psql은 INSERT 0 1과 경고를 반환했고 B에서는 v1이 읽혔습니다. 5초 쿼리 제한은 긴 쿼리를 취소했지만 복제 대기는 5초를 넘었습니다. macOS, Ubuntu, 별도 호스트의 Rocky Linux VM 두 대에서 결과가 일치했습니다.

| 조건 | 클라이언트 응답 | 직후 B 읽기 |
| --- | --- | --- |
| 기본 비동기 | 단절 중 | v1 |
| 동기 remote_apply | 재연결 후 | v2 |
| 동기 + 거래별 local | 단절 중 | v1 |
| pgduet | 단절 중 | v1 |
| 동기 대기 취소 | 단절 중 종료 0과 경고 | v1 |
| 동기 + 쿼리 제한 5초 | 재연결 후 | v2 |

[커밋 응답과 중복 요청 ID 실험](postgres.ko.md) · [주문 다시 넣어 보기](https://fjvbn2003.github.io/duet-lab/orders.html?lang=ko)

**대조 시험**  PostgreSQL 16.16의 한쪽에서 pgbench 단순 갱신 부하를 주고 세 방식의 순서를 여섯 가지로 바꿨습니다. 처리량은 여섯 중앙값의 중앙값, 차이는 순서별 기본 양방향 논리 복제 대비 증감률의 중앙값입니다. 공유 자원과 캐시의 영향이 있습니다. 커밋 응답 시점은 별도로 측정했습니다. 스트리밍 복제와 Patroni는 처리량 비교에서 제외했습니다.

| 환경 × 대수 | 기본 TPS | pgduet TPS | 차이 |
| --- | --- | --- | --- |
| macOS × 1 | 9,559 | 8,336 | -12.9% |
| Ubuntu × 1 | 1,323 | 1,271 | -0.6% |
| Rocky Linux × 2 | 1,334 | 1,348 | +0.2% |

[시험 자료](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/paired-benchmark.md) · [두 호스트 기록](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/two-guest.json) · [ordered-benchmark.json](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/ordered-benchmark.json) · [시험 버전 안내](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/README.ko.md)

기존 방식의 공식 자료  [Streaming replication](https://www.postgresql.org/docs/current/warm-standby.html) · [Logical conflicts](https://www.postgresql.org/docs/current/logical-replication-conflicts.html) · [Patroni modes](https://patroni.readthedocs.io/en/latest/replication_modes.html) · [Commit settings](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT) · [Wait events](https://www.postgresql.org/docs/16/monitoring-stats.html)

## mariaduet

**분리된 두 서버에서 서로 다른 행이 남으면 누가 정할까요?**

- **GTID replication · Galera**  동일한 투표권을 가진 Galera 두 대에서는 두 표가 모두 필요합니다. garbd로 표를 하나 더 추가하면 가용성이 달라지지만 참여자가 세 개가 됩니다. MariaDB 자체의 비동기 GTID 복제도 선택할 수 있습니다.
- **mariaduet**  두 GTID 서버를 읽기 전용으로 시작해 애플리케이션 쓰기를 한쪽에만 열고, 어느 쪽의 어떤 행을 복사할지 수리 전에 확인할 수 있습니다. 재시작하면 쓰기 권한이 다시 닫힙니다.
- **대가와 한계**  관리자 권한이 있으면 읽기 전용 제한을 우회할 수 있습니다. 제한이 없으면 양쪽에 충돌이 생길 수 있습니다. 수리 전에 두 버전을 보관하세요. 버려진 버전은 자동으로 병합되거나 보존되지 않습니다.

**직접 확인할 사항**

- 동일한 투표권을 가진 Galera 두 대로 통신을 끊고 양쪽 쓰기가 멈추는지 확인하세요. 수동 복구 시간도 잡아 두세요.
- mariaduet 양쪽을 읽기 전용으로 시작해 앱 쓰기를 한쪽만 여세요. 시험용 행을 충돌시킨 뒤 수리 미리보기를 확인하세요.

**반동기 복제에서 B가 수신한 행을 바로 읽을 수 있을까요?**

A에서만 썼습니다. B에서 반영만 멈추니 v2의 수신 확인은 왔지만 조회 결과는 v1이었습니다. 반영을 재개한 뒤 연결까지 끊자 A는 2초 제한을 넘겨 비동기로 바뀌었습니다. GTID 대기의 -1은 시간 초과, 0은 지정한 위치에 도달했다는 뜻입니다.

| 상태 | 반동기 | GTID 대기 | B 최신 행 |
| --- | --- | --- | --- |
| v1 정상 | ON | 0 | v1 |
| v2 반영 정지 | ON | -1 | v1 |
| v3 단절 | OFF | -1 | v2 |
| v4 단절 지속 | OFF | -1 | v2 |
| 재연결 | ON | 0 | v4 |

[세 환경의 기록과 실행 방법](confirmations.ko.md)

**대조 시험**  MariaDB 11.8.10에서 통신을 끊고 서로 다른 키를 넣자 기본 mariaduet은 양쪽에서 받았고 각 1표인 Galera는 양쪽 모두 WSREP 오류 1047로 거부했습니다. 복구 후 두 구성 모두 새 행이 복제됐습니다. 표는 같은 키로 충돌을 일으킨 별도 GTID 실험입니다. IDEMPOTENT는 복제 상태가 정상이었지만 두 행의 값이 뒤바뀌었습니다.

| 설정 | 충돌 | 이후 쓰기 | 수리 후 |
| --- | --- | --- | --- |
| IDEMPOTENT | 키 10, 20 불일치 | 반영 | 일치 |
| STRICT | 키 20 오류 1062 | 보류 | 일치 |

[시험 자료](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/replication-modes.md) · [두 호스트 기록](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/two-guest.json) · [galera.json](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/galera.json) · [replication-modes.json](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/test/results/replication-modes.json) · [시험 버전 안내](https://github.com/fjvbn2003/mariaduet/blob/e06f6717d951a83ab1c9c7901caeb0634c3bc645/README.ko.md)

기존 방식의 공식 자료  [Galera quorum](https://mariadb.com/docs/galera-cluster/high-availability/understanding-quorum-monitoring-and-recovery) · [Ring replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/multi-master-ring-replication) · [Semi-sync](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication) · [slave_exec_mode](https://mariadb.com/docs/server/ha-and-performance/standard-replication/replication-and-binary-log-system-variables#slave_exec_mode) · [Galera status](https://mariadb.com/docs/galera-cluster/reference/galera-cluster-status-variables)

## valkeyduet

**누가 복제본을 주 서버로 승격할 수 있나요?**

- **FAILOVER · WAIT · Sentinel**  FAILOVER로 계획 전환을 할 수 있습니다. WAIT로 복제본 응답을 요청해도 무손실이 보장되지는 않습니다. Sentinel은 장애 전환을 자동화하고 호환 클라이언트에 주 서버를 알려 줍니다. Sentinel 두 개에서 장애 감지 기준을 1로 낮춰도 전환 승인에는 두 표가 필요합니다.
- **valkeyduet**  계획된 전환과 장애 승격을 구분하고, 이전 주 서버를 다시 연결하기 전에 키를 대조합니다. 복제본 응답이 늦어질 때 주 서버가 쓰기를 받는 시간을 제한할 수 있습니다.
- **대가와 한계**  애플리케이션에서 쓰기 대상을 바꿔야 합니다. 지연 제한만으로 마지막 쓰기가 복제됐는지 알 수 없습니다. 캐시를 다시 만들거나 독립된 로그로 대조할 수 있어야 합니다.

**직접 확인할 사항**

- 자동 전환과 수동 승인 조건은 양립할 수 없습니다. 정책을 바꾼다면 Sentinel 배치와 클라이언트의 주 서버 탐색부터 검토하세요.
- 자동 전환을 끄고 valkeyduet으로 승격을 검토할 때 B에 남은 키와 클라이언트의 쓰기 기록을 대조하세요. 캐시 재생성도 연습하세요.

**두 번째 요청이 반영됐을까요?**

SET은 OK를 반환했지만 같은 연결에서 WAIT 1 100으로 확인한 복제본은 0대였습니다. 앱의 완료 조건은 1대였습니다. 연결을 복구하기 전과 후에 두 키를 직접 읽었습니다.

| 관찰 시점 | 응답 | A 요청 | B 요청 |
| --- | --- | --- | --- |
| macOS · 단절 | WAIT 0 | 1, 2 | 1 |
| macOS · 복구 | 재시도 없음 | 1, 2 | 1, 2 |
| Ubuntu · 단절 | WAIT 0 | 1, 2 | 1 |
| Ubuntu · 복구 | 재시도 없음 | 1, 2 | 1, 2 |

요청 2는 한 번만 보냈습니다. 마지막에 양쪽에서 값이 읽혔어도 고객에게 어떤 결과를 전달했는지 확인해야 합니다.

`python3 -m duet_lab.attempts` · [실제 응답과 재현 절차](attempts.ko.md)

**B에서 읽은 값이 AOF에도 기록됐을까요?**

같은 연결에서 SET, WAIT, WAITAOF를 순서대로 실행했습니다. 별도 실험에서 B만 RDB로 설정하자 WAIT는 1을 반환했고 B에서도 값을 읽었습니다. WAITAOF가 확인한 AOF 동기화는 A 한 대뿐이었습니다.

| 조건 | WAIT | WAITAOF A / B | B 조회 |
| --- | --- | --- | --- |
| 양쪽 AOF | 1 | 1 / 1 | v1 |
| 단절 | 0 | 1 / 0 | 없음 |
| 복구 후 | 1 | 1 / 1 | v3 |
| B는 RDB | 1 | 1 / 0 | v1 |

[세 환경의 기록과 실행 방법](confirmations.ko.md)

**대조 시험**  정상 연결된 Valkey 9.2.2 쌍을 네 번 새로 만들었습니다. FAILOVER와 switch는 전환 후 각각 B만 쓰기를 받았습니다. B를 직접 분리하면 양쪽에 같은 키의 다른 값이 남았습니다. 장애 승격 계획은 연결이 살아 있어 거부됐습니다. 별도 시험에서 Sentinel 두 개 중 하나만 멈추면 quorum 1이어도 CKQUORUM은 과반 부족으로 실패했습니다. A는 계속 쓰기를 받았고 B에도 값이 도착했습니다. 선출은 실행하지 않았습니다. 표는 별도 시험으로 복제망을 끊고 2초 뒤 A를 종료했습니다. WAIT는 복제본이 응답한 건만 집계했습니다. 누락 0건이 무손실을 보장하지 않습니다.

| 환경과 설정 | 확인 건수 | B에 없음 | WAIT 미확인 |
| --- | --- | --- | --- |
| macOS · SET | 692 | 293 | — |
| macOS · WAIT 1 100 | 359 | 0 | 10 |
| Ubuntu · SET | 957 | 417 | — |
| Ubuntu · WAIT 1 100 | 521 | 0 | 11 |

[시험 자료](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/acknowledgements.md) · [두 호스트 기록](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/two-guest.json) · [acknowledgements.json](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/acknowledgements.json) · [roles.json](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/test/results/roles.json) · [시험 버전 안내](https://github.com/fjvbn2003/valkeyduet/blob/49603164562df1a22ace9bb188bbe26217671e5a/README.ko.md)

기존 방식의 공식 자료  [Sentinel](https://valkey.io/topics/sentinel/) · [WAIT](https://valkey.io/commands/wait/) · [Replication](https://valkey.io/topics/replication/) · [FAILOVER](https://valkey.io/commands/failover/) · [REPLICAOF](https://valkey.io/commands/replicaof/)

## clickduet

**두 번째 복제본을 기다린 뒤 삽입 성공을 알려야 할까요?**

- **Keeper · insert_quorum**  ReplicatedMergeTree가 이미 데이터 파트를 복제합니다. 두 복제본을 기다리려면 insert_quorum을 2로 두세요. 한쪽이 없으면 클라이언트가 실패 또는 결과 미확정 응답을 처리해야 합니다. 조정 서비스에도 별도 정족수가 필요합니다.
- **clickduet**  clickduet은 Keeper 투표자 한 대와 비투표 복제본 한 대를 둡니다. 지연과 파티션 차이를 점검하고 수동 승격을 연습하며 복귀한 디스크에서 누락된 파트를 찾습니다. 필요하면 이 구성에서도 insert_quorum을 사용하세요.
- **대가와 한계**  비투표 복제본은 사라진 투표자를 자동 대체할 수 없습니다. 기본 설정으로 승인된 행이 승격 시점에 없을 수 있습니다. 행을 가진 유일한 디스크까지 잃으면 재합류로도 되찾지 못합니다.

**직접 확인할 사항**

- 필수 쓰기에는 insert_quorum을 2로 두세요. 시간 초과를 재현하고 재시도 전에 실제 행이 남았는지 확인하세요.
- clickduet을 쓴다면 입력 로그를 두 노드 밖에 따로 보관하세요. 수집 대상을 바꾸기 전에 성공 응답을 받은 ID와 B를 대조하세요.

**두 번째 요청이 반영됐을까요?**

insert_quorum을 2로 설정했더니 약 5초 뒤 UNKNOWN_STATUS_OF_INSERT(319)가 왔습니다. 연결을 복구하기 전과 후에 두 사본을 조회했습니다.

| 관찰 시점 | 응답 | A 요청 | B 요청 |
| --- | --- | --- | --- |
| macOS · 단절 | 319 | 1, 2 | 1 |
| macOS · 복구 | 재시도 없음 | 1, 2 | 1, 2 |
| Ubuntu · 단절 | 319 | 1, 2 | 1 |
| Ubuntu · 복구 | 재시도 없음 | 1, 2 | 1, 2 |

요청 2는 한 번만 보냈습니다. 마지막에 양쪽에서 값이 읽혔어도 고객에게 어떤 결과를 전달했는지 확인해야 합니다.

`python3 -m duet_lab.attempts` · [실제 응답과 재현 절차](attempts.ko.md)

**대조 시험**  B가 멈췄을 때 두 구성 모두 A의 Keeper가 imok로 답했습니다. 두 대 모두 투표하면 새 연결이 실패해 v1이 남았습니다. B가 learner면 A는 v2를 받았고 B 복귀 후 두 곳에서 v2를 읽었습니다. 별도 SQL 시험에서 정족수 삽입은 오류 319로 시간 초과됐지만 A에 행이 보였습니다. 표는 환경별 부하 시험 3회 합계입니다. 원래 디스크를 되살려 누락된 행을 복구했습니다. 디스크를 잃었다면 일부 행은 사라졌을 수 있습니다.

| 환경 | 승인 건수 | 승격 시 누락 | 재합류 후 누락 |
| --- | --- | --- | --- |
| macOS | 520 | 5 | 0 |
| Rocky Linux | 129 | 1 | 0 |
| Ubuntu | 411 | 38 | 0 |

[시험 자료](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/verify-scope.md) · [두 호스트 기록](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/two-guest.json) · [insert-receipts.json](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/insert-receipts.json) · [keeper-votes.json](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/test/results/keeper-votes.json) · [시험 버전 안내](https://github.com/fjvbn2003/clickduet/blob/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56/README.ko.md)

기존 방식의 공식 자료  [ReplicatedMergeTree](https://clickhouse.com/docs/engines/table-engines/mergetree-family/replication) · [Keeper](https://clickhouse.com/docs/guides/sre/keeper/clickhouse-keeper) · [Settings](https://clickhouse.com/docs/operations/settings/settings) · [Retry deduplication](https://clickhouse.com/docs/guides/developer/deduplicating-inserts-on-retries)

## etcdduet

**어느 쪽에 장애가 나도 계속 쓸 수 있어야 하나요?**

- **Raft · etcdctl**  etcd 투표자가 두 대면 쓰기에 두 표가 모두 필요합니다. 독립적인 투표자 세 대면 한 대를 잃어도 과반수입니다. 핵심 제어 시스템에서 구성을 바꿀 수 있다면 표준 3투표자 구성을 우선하세요.
- **etcdduet**  투표자 A와 비투표 복제본 B로 구성하면 B를 잃어도 A는 쓸 수 있습니다. 같은 리비전에서 두 사본을 비교하고 백업을 오프라인으로 점검합니다. A 장애 시 A를 먼저 격리하고 B 복구를 검토합니다.
- **대가와 한계**  B는 뒤처질 수 있고 스스로 리더가 되지 못합니다. B에서 복구하면 이미 승인된 쓰기가 빠질 수 있습니다. 세 투표자처럼 어느 한 대의 장애든 견디는 구조는 아닙니다.

**직접 확인할 사항**

- 투표자 두 대로는 이 요구를 충족할 수 없습니다. 두 대를 유지하려면 중단을 감수해야 합니다. 어느 한 대를 잃어도 과반수를 유지하려면 최소 세 표가 필요합니다.
- etcdduet은 A 장애로 서비스가 멈춰도 될 때만 검토하세요. A 격리, B의 마지막 리비전 확인, 클라이언트 재연결을 연습하세요.

**대조 시험**  투표자 두 대 중 하나가 멈추자 쓰기도 멈췄습니다. B가 비투표 복제본일 때는 A가 계속 쓸 수 있었습니다. 마지막 두 열은 통신을 끊고 2초 뒤 A를 강제 종료한 별도 시험입니다. 두 방향의 계획 전환 때는 모든 기록이 전달됐습니다. make-mirror는 시험 키의 리스를 보존하지 못했습니다.

| 환경 | 투표 2대, 한 대 정지 후 성공 | 비투표 B, A 승인 | B에 없음 |
| --- | --- | --- | --- |
| macOS | 0 | 641 | 323 |
| Ubuntu | 0 | 852 | 385 |
| Rocky | 0 | 487 | 228 |

[시험 자료](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/quorum.md) · [두 호스트 기록](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/two-guest.json) · [quorum.json](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/test/results/quorum.json) · [시험 버전 안내](https://github.com/fjvbn2003/etcdduet/blob/1641d807751e4ea7a44733e86206c7ea67d004aa/README.ko.md)

기존 방식의 공식 자료  [Quorum & failure tolerance](https://etcd.io/docs/v3.6/faq/) · [Membership](https://etcd.io/docs/v3.6/op-guide/runtime-configuration/) · [Learner design](https://etcd.io/docs/v3.5/learning/design-learner/)

## weedduet

**삭제한 파일이 돌아와도 되나요?**

- **Volume replication 001 · filer.sync**  SeaweedFS는 한 클러스터 안에서 볼륨을 복제할 수 있습니다. 내장 filer.sync도 두 Filer 사이에서 변경을 전달합니다. 구성을 이미 운영하고 대조 절차가 있다면 이 기능만으로 충분할 수 있습니다.
- **weedduet**  weedduet은 독립된 두 사이트의 filer.sync에 상태 확인용 파일, 바이트 검증, 범위를 제한한 수리 미리보기를 더합니다. 경로별 쓰기 주체를 정하고 별도 저장한 해시로 양쪽이 함께 바뀐 경우도 확인하세요.
- **대가와 한계**  수리로 삭제된 파일이 되살아날 수 있습니다. 더 늦은 수정이 검토 전에 다른 내용을 덮을 수도 있습니다. 전체 본문을 검사하면 전송량이 늘어납니다. 복구용 버전 백업을 따로 보관하세요.

**직접 확인할 사항**

- SeaweedFS 단일 클러스터에서는 볼륨 배치부터 살펴보세요. 독립된 Filer 두 곳이라면 동시 수정 시 filer.sync의 결과를 확인하세요.
- 쓰기와 동기화를 멈추고 독립적으로 확인한 디렉터리 해시로 weedduet restore-missing을 미리 실행하세요. 충돌이 있으면 양쪽 원본을 먼저 검토하세요.

**새 하트비트를 받았다면 파일도 전부 도착했을까요?**

처음 두 파일을 복제하고 B의 동기화만 멈춘 뒤 열 개를 더 썼습니다. 중단 시점에 A의 로그에서 찾은 파일 이름 수와 동기화 재개 후 B에서 읽은 본문 수를 비교했습니다. 모든 조건에서 두 번씩 새 하트비트를 확인했습니다. 두 Docker 환경의 결과가 같았습니다.

| A의 상태 | 로그의 ID | B 본문 | 누락 |
| --- | --- | --- | --- |
| 계속 실행 | 2 | 12 | 0 |
| 초기 강제 종료 | 2 | 2 | 10 |
| 중간 강제 종료 | 7 | 7 | 5 |
| 후기 강제 종료 | 12 | 12 | 0 |

`./duet-lab compare-seaweedfs` · [재현 절차와 해석 범위](seaweed.ko.md)

**볼륨 복제에서 상대 노드와 연결이 끊기면 어떻게 되나요?**

**대조 시험**  SeaweedFS 3.85에서 B를 중지하고 확인했습니다. 볼륨을 001로 복제하는 단일 클러스터는 기존 파일을 읽을 수 있었지만 새 업로드는 거부했습니다. 독립 사이트에서는 A가 파일을 받았고 B 복귀 후 양쪽에서 같은 내용을 읽었습니다. 표는 별도로 충돌을 만든 시험입니다. filer.sync가 끝나고 양쪽에 파일이 4개씩 있었지만 경로 5개가 달랐고 수리 중 삭제한 파일도 되살아났습니다. 별도의 누락 시험에서는 승인한 경로와 충분한 복사 한도가 있어야 27개를 복원할 수 있었습니다. 양쪽 100개씩을 다시 읽어 검증했습니다.

| 단계 | 확인·조치 | 차이 |
| --- | --- | --- |
| filer.sync | 양쪽 파일 4개씩 | 5개 경로 |
| 수리 | 파일 3개 복사 | 2개 경로 |
| 수동 정리 | 파일·디렉터리 충돌 해결 | 0개 경로 |

[시험 자료](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/conflict-repair.md) · [두 호스트 기록](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/two-guest.json) · [conflict-repair.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/conflict-repair.json) · [restore-missing.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/restore-missing.json) · [volumes.json](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/results/volumes.json) · [시험 버전 안내](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/README.ko.md)

기존 방식의 공식 자료  [filer.sync 3.85](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/command/filer_sync.go) · [Volume replication](https://github.com/seaweedfs/seaweedfs/wiki/Replication) · [Filer API](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Server-API)

## sqliteduet

**이전 정상 백업이 오늘 요청한 복구본으로도 통과할까요?**

- **Online Backup API · Litestream**  SQLite의 온라인 백업 기능은 일관된 사본을 만듭니다. Litestream은 WAL 변경을 지속적으로 복제해 보관 기간 내 시점 복구를 지원합니다. 자주 복구 지점을 남겨야 한다면 먼저 검토하세요.
- **sqliteduet**  SQLite 백업으로 파일을 만든 뒤 HMAC으로 애플리케이션 정보, 노드 쌍, 새 요청을 파일에 연결합니다. B에서 요청값을 관리하고 새 경로에만 복구합니다.
- **대가와 한계**  인증을 통과한 백업에도 이후 쓰기는 빠질 수 있습니다. 전체 파일 검증에는 시간과 공간이 듭니다. 비밀키는 별도 경로로 전달하고 요청값은 매번 새로 만드세요.

**직접 확인할 사항**

- Litestream 보관 기간 안에서 복구 시점을 고르세요. 새 경로로 복구하고 해당 시점의 앱 기록을 확인하세요.
- sqliteduet 백업마다 B에서 새 요청값을 발급하세요. 이전의 정상 사본을 넣어 B가 거부하는지 확인하세요.

**두 백업 사이에 삭제한 주문도 복원할 수 있나요?**

첫 백업에 주문 1이 들어 있었습니다. 2를 넣고 복제를 확인한 다음 한 거래에서 2를 삭제하고 3을 넣었습니다. 둘째 백업을 받고 파일을 하나씩 복원했습니다.

| 복원 지점 | 도구 | 확인한 주문 |
| --- | --- | --- |
| 첫 백업 | sqliteduet | 1 |
| 둘째 백업 | sqliteduet | 1, 3 |
| 삭제 직전 | Litestream | 1, 2 |
| 최신 | Litestream | 1, 3 |

[복원 기록과 실험 절차](sqlite.ko.md)

**이전 요청에 대한 백업을 거부할 수 있나요?**

**대조 시험**  수동 백업 두 번 사이에 생겼다가 삭제된 주문 2는 Litestream 0.5.20에서만 복구했습니다. 각 변경이 로컬 복제 저장소에 도착할 때까지 기다린 결과입니다. 삭제 전 sqliteduet 백업을 한 번 더 받아도 보존할 수 있는 주문입니다. 별도 시험에서 두 사본 모두 integrity_check를 통과했지만 새 요청값과 일치한 사본은 최신 것뿐이었습니다.

| 파일 | 무결성 검사 | 새 요청 |
| --- | --- | --- |
| 이전 사본 1행 | ok | 거부 |
| 새 사본 2행 | ok | 수락 |

[시험 자료](https://github.com/fjvbn2003/duet-lab/blob/main/examples/controls.json) · [두 호스트 기록](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/README.ko.md)

기존 방식의 공식 자료  [Online Backup API](https://www.sqlite.org/backup.html) · [integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) · [Litestream](https://litestream.io/how-it-works/) · [Restore options](https://litestream.io/reference/restore/) · [File replica](https://litestream.io/guides/file/)

## couchduet

**A에서 문서를 삭제하면 B에서도 지워야 할까요?**

- **CouchDB Replicator**  CouchDB의 내장 복제기는 일회성 또는 지속 방식으로 실행하며 삭제 리비전과 충돌한 리비전 분기를 전달할 수 있습니다. 애플리케이션에 충돌 처리 규칙이 있는 활성 데이터베이스에 유리합니다.
- **couchduet**  변경을 잠시 멈출 수 있는 작은 DB에서 문서와 첨부파일을 미리 확인합니다. B에만 있는 문서는 보존합니다. 적용 전에 충돌 하나라도 감지하면 무관한 쓰기도 시작하지 않습니다.
- **대가와 한계**  전체 최종 리비전을 읽으므로 메모리와 전송량이 듭니다. 보존한 문서가 있으면 일치 검사는 계속 차이를 보고합니다. 보안 설정과 디자인 문서, 전체 이력은 별도로 관리해야 합니다.

**직접 확인할 사항**

- CouchDB 내장 복제기로 삭제된 문서와 충돌한 두 리비전을 전송해 보세요. 앱에서 충돌을 해소할 기준을 정하세요.
- 양쪽 변경을 멈추고 couchduet이 B에만 있는 문서를 보존하는지, 충돌이 있으면 다른 문서도 복사 전에 멈추는지 확인하세요.

**대조 시험**  CouchDB 3.5.3 내장 일회성 복제는 삭제를 전달했고 충돌한 두 버전과 별개 문서도 복사했습니다. couchduet은 원본에서 삭제된 문서를 B에 남겼고, 충돌한 묶음에서는 별개 문서까지 보류했습니다. 두 경우 모두 최종 리비전을 각각 읽어 확인했습니다.

| 변경 | 기본 복제 | couchduet |
| --- | --- | --- |
| 원본 삭제 | 전파 | 보류 |
| 충돌한 B의 활성 버전 | 2개 | 1개 |
| 묶음 내 별개 문서 | 추가 | 보류 |

[시험 자료](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/tests/replicator.json) · [두 호스트 기록](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/README.ko.md)

기존 방식의 공식 자료  [Replication](https://docs.couchdb.org/en/stable/replication/intro.html) · [Conflicts](https://docs.couchdb.org/en/stable/replication/conflicts.html) · [Backups](https://docs.couchdb.org/en/stable/maintenance/backups.html)

## natsduet

**중단된 재생을 이어서 실행해도 될까요?**

- **Mirror · Snapshot**  내장 미러는 원본 스트림 하나를 지속적으로 따라갑니다. 스트림 상태와 소비자 복구도 중요하다면 JetStream 백업과 복구를 검토하세요. 운영 중인 대형 스트림에는 이런 기능이 더 적합합니다.
- **natsduet**  격리된 대상에서 기존 메시지의 순번, 주제, 본문, 지원하는 헤더를 전부 대조합니다. 빠진 마지막 구간만 승인하고 쓰면서 기대 순번을 확인합니다.
- **대가와 한계**  첫 순번부터 빠짐없이 이어져야 합니다. 중간 누락이나 삭제 이력, 대상 소비자가 있으면 재생을 거절합니다. 소비자 위치, 타임스탬프, 정책과 정확히 한 번의 처리는 보장 범위 밖입니다.

**직접 확인할 사항**

- JetStream 미러로 시작하세요. 원본에서 메시지 하나를 지우고 미러에서 보존 여부를 확인하세요. 소비자 상태는 별도로 백업하세요.
- natsduet을 쓰기 전에 첫 순번부터 빠진 메시지가 없는지 확인하세요. 소비자를 분리하고 순번 하나가 빠진 경우도 시험하세요.

**두 미러의 지연이 모두 0이면 같은 메시지가 남아 있을까요?**

1~3번을 복사하고 B를 중지했습니다. A에서 4번과 5번을 넣고 2번과 4번을 삭제한 뒤 6번을 넣었습니다. B를 재시작하고 그곳에 새 미러를 추가했습니다. 먼저 복사한 곳에만 2번이 남았고 4번은 어디에도 없었습니다. 원본 순번이 비어 수동 재생은 중단됐습니다. A를 중지한 뒤에도 B에서 같은 결과를 읽었습니다.

| 스트림 | 미러 지연 | 읽은 순번 |
| --- | --- | --- |
| A 원본 | — | 1, 3, 5, 6 |
| B 기존 미러 | 0 | 1, 2, 3, 5, 6 |
| B 새 미러 | 0 | 1, 3, 5, 6 |
| B natsduet | — | 1, 2, 3 |

[NATS 서버 두 대에서 재현하기](mirrors.ko.md)

**별도 실험 · A 안의 미러**

**대조 시험**  NATS 2.15.3에서 1~3번 복사 뒤 A에서 2번을 지우고 4번을 보냈습니다. A와 같은 호스트의 JetStream 미러에는 1~4번이 남았습니다. natsduet은 원본의 빈 순번을 감지해 B를 1~3번에서 멈췄습니다. 미러와는 삭제 뒤 동작만 비교했습니다.

| 스트림 | 첫 복사 후 | 2 삭제, 4 추가 후 |
| --- | --- | --- |
| 원본 | 1, 2, 3 | 1, 3, 4 |
| JetStream 미러 | 1, 2, 3 | 1, 2, 3, 4 |
| natsduet | 1, 2, 3 | 1, 2, 3 |

[시험 자료](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/tests/mirror.json) · [두 호스트 기록](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/README.ko.md)

기존 방식의 공식 자료  [Sources & mirrors](https://docs.nats.io/nats-concepts/jetstream/source_and_mirror) · [Disaster recovery](https://docs.nats.io/running-a-nats-service/nats_admin/jetstream_admin/disaster_recovery)

## s3duet

**같은 키에 다른 내용이 들어 있으면 어떻게 할까요?**

- **rclone · S3 Replication**  rclone copy는 대상에만 있는 키를 남기고 --immutable을 붙이면 기존 객체의 변경을 거부합니다. sync는 삭제도 반영할 수 있고 check는 사본을 대조합니다. AWS S3에는 비동기 복제도 있습니다. 일반 전송이나 지속적 복제에 유리합니다.
- **s3duet**  작고 변경되지 않는 경로에서 양쪽 본문과 일부 메타데이터를 읽습니다. 충돌이 있으면 일괄 적용을 차단합니다. 검토 후 같은 키가 생기면 조건부 생성으로 보호합니다. B에만 있는 객체도 남깁니다.
- **대가와 한계**  양쪽 저장소가 필요한 조건부 요청을 지원해야 합니다. 전체 읽기에는 비용이 듭니다. 과거 버전과 삭제 마커, 객체 잠금, 태그, ACL은 복사하지 않습니다. 남겨 둔 키는 계속 차이로 표시됩니다.

**직접 확인할 사항**

- rclone sync를 --dry-run으로 실행해 대상에만 있는 키를 확인하세요. AWS에서 지속적으로 복제할 때는 복제 및 삭제 규칙부터 검토하세요.
- 격리된 경로에 s3duet을 적용해 보세요. 한 키가 충돌할 때 무관한 새 키까지 검토 전에는 복사되지 않는지 확인하세요.

**대조 시험**  RustFS 키 3개로 비교했습니다. copy와 sync는 충돌 객체를 덮어썼고 sync만 B 전용 키를 삭제했습니다. copy --immutable은 덮어쓰기를 거부하면서 새 키는 복사했습니다. s3duet은 충돌 해소 후 새로 승인할 때까지 새 키도 보류했습니다.

| 방법 | 충돌 객체 | B 전용 | 새 키 |
| --- | --- | --- | --- |
| copy | 덮어씀 | 보존 | 복사 |
| sync | 덮어씀 | 삭제 | 복사 |
| copy --immutable | 보존 | 보존 | 복사 |
| s3duet | 보존 | 보존 | 보류 |

[시험 자료](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/tests/rclone.json) · [두 호스트 기록](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/README.ko.md)

기존 방식의 공식 자료  [rclone copy](https://rclone.org/commands/rclone_copy/) · [rclone sync](https://rclone.org/commands/rclone_sync/) · [rclone check](https://rclone.org/commands/rclone_check/) · [S3 Replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html) · [rclone --immutable](https://rclone.org/docs/#immutable)

## ociduet

**복구할 때 태그와 이미지 외에 서명과 증명까지 필요한가요?**

- **Skopeo · ORAS**  Skopeo copy --all로 여러 아키텍처의 이미지를 복사할 수 있습니다. 양쪽을 다이제스트로 지정하고 --preserve-digests를 쓰면 태그를 그대로 둘 수 있습니다. ORAS는 참조 아티팩트도 재귀적으로 복사합니다. 레지스트리 지원과 서명 정책을 확인하세요.
- **ociduet**  릴리스를 다이제스트로 고정하고 적용 전에 태그를 다시 확인합니다. 검증된 레이어를 재사용하며 대상 태그는 바꾸지 않습니다. A 없이도 B에서 내보내고 검토한 다이제스트로 배포할 수 있습니다.
- **대가와 한계**  지원하는 SHA-256 이미지 그래프만 포함합니다. 참조 아티팩트와 증명, 서명은 별도 절차가 필요합니다. 해시만으로 빌드 주체를 알 수 없습니다. 태그 없는 데이터가 정리되지 않게 보호하세요.

**직접 확인할 사항**

- 양쪽을 다이제스트로 지정해 Skopeo를 써 보세요. 참조 아티팩트까지 필요하면 ORAS를 검토하고 신뢰 정책에 따라 서명을 확인하세요.
- 검토 후 원본 태그를 옮겨 ociduet이 이전 계획을 거부하는지 보세요. B에서 내보낸 뒤 배포 전에 다이제스트를 대조하세요.

**대조 시험**  원본 태그가 이동한 뒤 Skopeo 1.13.3과 1.22.2에 태그를 지정하면 B 태그도 새 이미지로 바뀌었습니다. 양쪽을 다이제스트로 지정하면 B 태그가 보존되고 검토한 이미지가 복사됐습니다. ociduet은 만료된 계획을 거부했고 다이제스트 승인 후 같은 결과를 냈습니다. 이 복사만 필요하면 Skopeo로 충분합니다.

| 복사 방식 | B의 태그 | 검토한 이미지 |
| --- | --- | --- |
| Skopeo 태그 지정 | 변경 | 다른 이미지 복사 |
| Skopeo 해시 지정 | 유지 | 복사 |
| ociduet 해시 승인 | 유지 | 복사 |

[시험 자료](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/tests/skopeo.json) · [두 호스트 기록](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/README.ko.md)

기존 방식의 공식 자료  [Skopeo copy](https://github.com/containers/skopeo/blob/main/docs/skopeo-copy.1.md) · [ORAS cp](https://oras.land/docs/commands/oras_cp/) · [OCI layout](https://github.com/opencontainers/image-spec/blob/main/image-layout.md)

## gitduet

**원본에서 지운 브랜치를 대기 저장소에서도 지울까요?**

- **git push --mirror · bundle**  git push --mirror는 강제 갱신과 삭제도 전달해 참조를 맞춥니다. 오프라인 전송에는 git bundle을 쓰고 수신 측에 필요한 기반 객체가 있는지 확인하세요.
- **gitduet**  B에서 이전과 새 객체 ID를 검토합니다. 브랜치와 태그 생성, 브랜치를 앞으로만 이동하는 갱신을 허용합니다. B 전용 참조는 남기고, 태그 변경이나 분기가 있으면 참조 갱신 전에 멈춥니다.
- **대가와 한계**  보존한 브랜치가 있으면 일치 검사는 차이를 보고합니다. 이력이 길면 임시 디스크가 많이 필요합니다. LFS, 서브모듈, 노트, 호스팅 정보, 권한과 HEAD 선택을 따로 관리해야 합니다.

**직접 확인할 사항**

- 테스트용 미러에서 git push --mirror --dry-run을 실행하세요. 실제로 보내기 전에 강제 갱신과 삭제를 모두 검토하세요.
- 갈라진 브랜치와 이동한 태그로 gitduet이 B의 참조를 보존하는지 확인하세요. A에 접속하지 않고 작업 디렉터리를 복원해 보세요.

**대조 시험**  두 방식 모두 main을 갱신했습니다. 미러는 삭제와 태그 이동까지 반영했습니다. gitduet은 B의 브랜치를 보존하고 태그 이동을 거절했습니다. 참조 일치와 이력 보존 중 어느 쪽이 필요한지 정하세요.

| A의 변경 | git push --mirror | gitduet |
| --- | --- | --- |
| main 전진 | 반영 | 반영 |
| 브랜치 삭제 | B에서도 삭제 | B에서 유지 |
| 태그 이동 | B에서도 이동 | 거절 |

[시험 자료](https://github.com/fjvbn2003/duet-lab/blob/main/examples/controls.json) · [두 호스트 기록](https://github.com/fjvbn2003/gitduet/blob/5247cff7246a26669cee6971cb833bf88b209e91/tests/two-guest.json) · [시험 버전 안내](https://github.com/fjvbn2003/gitduet/blob/5247cff7246a26669cee6971cb833bf88b209e91/README.ko.md)

기존 방식의 공식 자료  [git push](https://git-scm.com/docs/git-push) · [git bundle](https://git-scm.com/docs/git-bundle)

## 엔진별 실험 재현

각 프로젝트의 시험 버전을 내려받아 전용 테스트 호스트에서 실행하세요. 컨테이너와 로컬 데이터를 폐기해도 되는지 먼저 확인하세요. 시험 중 컨테이너를 만들고 제거하며 네트워크를 분리하거나 데이터를 삭제합니다. 운영 주소나 운영 계정은 사용하지 마세요.

| 저장소 | 실행 방법 |
| --- | --- |
| duet-lab | `python3 -m duet_lab.confirmations --record new-confirmations.json` |
| duet-lab | `python3 -m duet_lab.nats_control --record new-mirrors.json` |
| duet-lab | `./duet-lab compare-postgres --json comparison.json` |
| duet-lab | `./duet-lab compare-sqlite --litestream /path/to/litestream --fetch` |
| pgduet | [pgbench 구성](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/test/results/paired-benchmark.md) |
| mariaduet | `make compare` · `test/scenarios.sh t03 t04` |
| valkeyduet | `make compare` · `test/scenarios.sh t03` |
| weedduet | `make compare` · `test/scenarios.sh t03 t11` |
| clickduet | `make compare` · `test/scenarios.sh s06 s17` |
| etcdduet | `test/scenarios.sh e01 e02 e04 e05 e10 e14` |
| couchduet, natsduet | `make compare` |
| s3duet | `make compare` (rclone) |
| ociduet | `make offline-reader compare` (Skopeo) |

Duet Lab에서 `python3 -m duet_lab.comparison --verify`를 실행하면 버전을 고정한 시험 자료를 내려받아 SHA-256을 확인합니다. 실시간 복제 도구 6개와 CouchDB, NATS의 표에 표시한 수치도 원자료와 대조합니다. 내려받은 파일을 실행하지 않습니다.

## Git과 SQLite 대조 시험 재현

신뢰할 수 있는 Duet Lab 저장소에서 Python 3.9 이상과 Git으로 실행하세요. 첫 명령은 오프라인으로 결과를 확인합니다. 둘째 명령은 버전을 고정한 두 스크립트를 내려받아 SHA-256을 대조하고 임시 디렉터리에서 실행합니다. 실행 전에 코드를 검토하세요.

```sh
python3 -m duet_lab.controls
python3 -m duet_lab.controls --fetch --json controls-local.json
```

오프라인에서 실행하려면 `--fetch`를 `--checkouts DIR`로 바꾸세요. DIR 아래에 지정 버전의 `gitduet`과 `sqliteduet` 폴더가 필요합니다. 결과 파일은 새 경로를 사용하세요.
