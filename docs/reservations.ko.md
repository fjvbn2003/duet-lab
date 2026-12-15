# 주문 버튼을 두 번 누르면 재고도 두 번 줄어들까요?

[English](reservations.md) · [예약 SQL](../examples/reservations.sql) · [PostgreSQL 복제 방식](postgres.ko.md) · [다섯 가지 요청을 직접 선택해 보기](https://fjvbn2003.github.io/duet-lab/orders.html?lang=ko) · [macOS](../examples/reservations.json) · [Ubuntu](../examples/reservations.linux.json) · [두 VM에서 얻은 기록](../examples/reservations.guests.json)

주문 `o3`에 재고 세 개가 필요합니다. PostgreSQL에서 답을 받기 전에 앱의 대기 시간이 끝났습니다. 고객이 다시 눌러 새 요청 ID가 만들어지면 재고도 다시 줄어들까요?

**두 번째 요청에 어떤 ID가 남아 있는지에 따라 달라집니다.** 이 예제는 한 서버에서만 쓰기를 받고 요청 ID와 주문 ID, 수량, 확정된 예약 번호를 함께 보관합니다. 주문 ID가 같으면 요청 ID를 새로 만들어도 중복 예약을 막습니다. 두 ID를 모두 바꾸면 같은 사람이 같은 의도로 누른 버튼인지 데이터만 보고는 알 수 없습니다.

| 복구 뒤 보낸 요청 | SQL 결과 | 추가로 예약한 수량 |
| --- | --- | ---: |
| 같은 요청, 주문, 수량 | `replayed`와 원래 예약 번호 | 0 |
| 같은 요청 ID로 수량이나 주문 변경 | `request_mismatch`, 예약 번호 없음 | 0 |
| 새 요청 ID로 같은 주문 | `order_taken`, 예약 번호 없음 | 0 |
| 새 요청 ID와 새 주문 ID로 같은 수량 | `applied`와 새 예약 번호 | 거래 안에서 3개, 재고 1개를 확인하고 롤백 |

트랜잭션 안에서 받은 예약 번호는 아직 확정되지 않았습니다. 커밋 결과를 확인하세요. 응답을 기다리다 중단했다면 **두 ID를 모두 보존**하고 최초 요청과 외부 서비스의 처리 결과부터 확인하세요. 응답을 알 수 없다고 ID를 새로 만들어 재시도하면 중복될 수 있습니다.

## 관찰 결과 재현하기

저장소 루트에서 아래 명령을 실행하면 서버를 띄우지 않고 SQL 파일의 해시, 저장한 결과와 건수를 대조합니다. 저장한 자료의 작성자를 인증하지는 않습니다.

```sh
python3 -m duet_lab.reservations
python3 -m duet_lab.reservations --replay examples/reservations.linux.json
python3 -m duet_lab.reservations --replay examples/reservations.guests.json
```

새로 시험하려면 전용 로컬 Docker 호스트를 사용하세요. PostgreSQL 두 대를 임시로 만들고 복제망을 분리합니다. 호스트에 앱 접속 포트를 열지 않습니다. 별도의 Duet 실행 파일은 필요 없습니다. [고정한 PostgreSQL 이미지](../engines.lock.json)를 미리 받아 뒀다면 `--local-only`를 추가해 로컬에 있는 이미지만 사용하세요. 새 파일 이름을 지정합니다.

```sh
python3 -m duet_lab.reservations --record new-orders.json
python3 -m duet_lab.reservations --replay new-orders.json
```

## 한 문장으로 처리했더니 결과가 0행이었습니다

첫 번째 삽입을 커밋하기 전에 두 번째 세션에서 아래 SQL을 실행했습니다. [두 번째 세션이 첫 번째 세션의 잠금을 기다리는지](https://www.postgresql.org/docs/16/functions-info.html) 확인한 뒤 첫 번째 삽입을 커밋했습니다. 두 번째 세션은 **0행**을 돌려받았습니다. 이후 따로 조회하니 `r0` 행이 있었습니다.

```sql
WITH inserted AS (
    INSERT INTO retry_probe VALUES ('r0')
    ON CONFLICT DO NOTHING RETURNING request_id
)
SELECT request_id FROM inserted
UNION ALL
SELECT request_id FROM retry_probe WHERE request_id = 'r0';
```

[READ COMMITTED](https://www.postgresql.org/docs/16/transaction-iso.html#XACT-READ-COMMITTED)에서는 다른 트랜잭션이 삽입한 행이 고유 키 검사를 통과했어도 현재 SQL문이 읽는 시점에는 그 행이 보이지 않을 수 있습니다. [예제 함수](../examples/reservations.sql)는 고유 키 충돌이 나면 [VOLATILE 함수](https://www.postgresql.org/docs/16/xfunc-volatility.html) 안의 다음 SQL문에서 기존 요청을 조회합니다. 이미 받은 주문은 변경하거나 삭제하지 않는다는 전제가 있습니다. 다른 격리 수준은 이 예제에서 거부합니다.

동일한 예약 요청 두 개를 이렇게 겹쳐 보냈습니다. 첫 거래가 커밋되면 두 번째 호출은 기존 예약 번호를 받았습니다. 첫 거래가 롤백되면 두 번째 호출이 새 번호로 예약했습니다. 두 경우 모두 최종 예약과 발송 대기 기록은 각각 한 건만 늘었습니다.

## 대기 시간을 넘긴 뒤에 온 응답

PostgreSQL 16.16의 물리 스트리밍 복제를 사용했습니다. A만 쓰고 B를 `remote_apply` 대기 서버로 지정했습니다. 재고 차감을 보존해야 하는 경우를 위해 [pgduet과 비교할 수 있는 기본 복제 방식](compare.ko.md#pgduet)을 택했습니다. 쓰기 가능한 서버 두 대에 이 예제를 따로 설치하지 마세요.

1. 처음 재고는 10개입니다. 앞선 두 시험에서 1개와 2개를 예약해 7개가 남았습니다. 복제망을 끊고 3개를 예약하는 요청을 한 번 보냅니다.
2. PostgreSQL에서 `SyncRep` 대기를 확인한 뒤 클라이언트 응답을 250ms 더 기다립니다. 호출자가 대기를 중단해도 시험 프로그램은 같은 연결을 계속 유지합니다. SQL을 취소하거나 요청을 다시 보내지 않습니다.
3. 이때 양쪽 모두 재고 7개, 예약 2건이 보였습니다. 연결을 복구하니 처음 보낸 요청이 완료됐습니다. 두 서버의 요청 ID, 주문 ID, 수량, 예약 번호, 발송 대기 기록을 모두 읽어 비교한 뒤에만 위 표의 중복 요청을 보냈습니다.
4. 4개가 남았을 때 5개를 요청해 `P0002` 오류를 확인했습니다. 이어서 시험용 제약 조건으로 발송 대기 기록을 추가할 때 `23514` 오류를 일으켰습니다. 두 번 모두 각 서버에서 예약 3건, 발송 대기 3건, 재고 4개를 확인했습니다. [PL/pgSQL 오류 처리](https://www.postgresql.org/docs/16/plpgsql-control-structures.html#PLPGSQL-ERROR-TRAPPING)를 참고하세요.

서로 다른 Kubernetes 워커의 Rocky Linux VM 두 대에서는 일반 사용자 권한의 Podman과 별도 WireGuard 경로를 사용했습니다. 2,102ms 동안 복제 패킷 5개가 차단됐습니다. Docker에서는 네트워크 연결을 해제했습니다. 수치는 해당 시험의 관측값입니다. 경고와 성공 종료가 같이 나왔던 [복제 대기 취소 시험](postgres.ko.md)과 비교해 보세요.

## 서비스에 적용하기 전에

[SQL 예제](../examples/reservations.sql)는 고객사 한 곳과 재고 한 행을 전제로 합니다. 주문 처리와 예약 번호, 발송 대기 기록을 한 트랜잭션에 저장합니다. 서비스용 접근 권한을 부여하지 않습니다. 비어 있는 실습 데이터베이스에서만 사용하세요.

- 실제로는 인증된 고객사별로 두 ID의 범위를 나누고 상품, 금액, 통화, 배송지 등 결과에 영향을 주는 모든 입력을 비교해야 합니다. 가능한 재시도 기간보다 오래 기록을 보관하세요. 이 예제는 성공한 예약만 저장하며 보관 기간을 관리하지 않습니다.
- 역할을 바꾸기 전에 기존 쓰기 노드를 격리하고 [성공 및 미확인 요청을 독립적으로 대조](../monitoring/window.ko.md)하세요. DB 이력을 잃으면 중복 확인에 필요한 기록도 사라질 수 있습니다.
- 실제 발송은 하지 않았습니다. 운영 환경에서는 [발송 처리기가 같은 메시지를 두 번 전달](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)할 수 있습니다. 수신 측에서도 고정된 메시지 ID를 확인하고, 전송 직후 응답을 받기 전에 장애가 난 상황을 시험하세요.
- 재고 한 행에 요청이 몰리면 잠금을 기다립니다. 권한, 처리량, 대기 시간과 오류 처리는 실제 스키마로 따로 검증해야 합니다. 이 예제가 자동 승격이나 쓰기 재개를 승인하지 않습니다.
