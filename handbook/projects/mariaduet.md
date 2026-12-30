## B has v2 in the relay log and v1 in the table

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en) · [Start locally](https://github.com/fjvbn2003/mariaduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.md)

[![B has acknowledged two writes but still reads v1, one transaction behind A.](https://fjvbn2003.github.io/duet-lab/diagrams/mariaduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en&step=1)

In a MariaDB 11.8.10 lab we enabled [semi-synchronous replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication) and paused only the SQL thread on B. B acknowledged receipt of `v2` after flushing it to the relay log. The receipt count rose from 1 to 2. Waiting for its GTID returned `-1` and the query still showed `v1`. After applying the transaction, B also showed `v2`.

**When to stop**  Keep reads off B until it has applied the required GTID. Capture the ID on the connection that made the write and check the actual row on B. Isolate the old writer before changing roles.

Choose mariaduet for operator-reviewed GTID recovery. If success must mean that a majority agreed, evaluate a quorum design and the effect of losing one of two service nodes.

### B is open. Why does it still return 503?

A took order 1. Someone opened B, but both probes still have A's ID. [Read the third row of the diagram](https://github.com/fjvbn2003/mariaduet/blob/91bedd4dd9e0bf916d30250ec70de12c4f19aee3/docs/routing.md#pin-the-writer-to-a-server-id) to see what each server reports.

[Check the orders and existing sessions](https://github.com/fjvbn2003/mariaduet/blob/91bedd4dd9e0bf916d30250ec70de12c4f19aee3/docs/operations.md#approve-a-writer) before the operator approves the move. Only then set `--writer 2` on both hosts. `serve` cannot block a direct database connection. The mariaduet in Duet Lab RC2 has no `serve` command.

### Did order 2 go through twice?

In a separate trial we sent order 2 to A once. Both servers reported a prepared transaction. The IDs matched. [Read the two ledgers](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en) after rollback and after commit. Both trials ended with zero pending.

Keep writes closed while you reconcile the coordinator’s decision with the order and the app’s reply. [Check both hosts with `--check-xa`](https://github.com/fjvbn2003/mariaduet/blob/4c70ee63013a94ded590ecb40508100d574ea7a8/docs/xa.md). This option was added after RC2.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 릴레이 로그에는 v2, SELECT 결과는 v1

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/mariaduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.ko.md)

[![두 번째 변경을 수신한 B에서 아직 v1만 읽힙니다. A의 마지막 쓰기는 v2입니다.](https://fjvbn2003.github.io/duet-lab/diagrams/mariaduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko&step=1)

MariaDB 11.8.10에서 [반동기 복제](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication)를 별도로 켜고 B의 SQL 스레드만 멈췄습니다. B가 `v2`를 릴레이 로그에 쓰고 디스크에 반영하자 수신 확인 횟수가 1에서 2로 늘었습니다. 그때 GTID 대기 결과는 `-1`이었고 조회 결과에는 `v1`만 있었습니다. SQL 스레드를 다시 시작한 뒤 B에서도 `v2`가 읽혔습니다.

**중단할 때**  B에 필요한 GTID가 반영되기 전에는 조회를 넘기지 마세요. 쓰기에 사용한 연결에서 GTID를 얻고 B에서 실제 행도 조회하세요. 쓰기 서버를 바꿀 때는 기존 서버를 먼저 격리하세요.

GTID와 데이터를 운영자가 직접 확인하고 복구하려면 mariaduet을 살펴보세요. 성공 응답에 과반 동의가 필요하다면 정족수 구성과 두 노드 중 한 대를 잃을 때의 영향을 검토하세요.

### B가 열렸는데 왜 503일까요?

A에서 주문 1번을 받은 뒤 B를 열었습니다. 양쪽 `serve`에는 아직 A의 번호가 남아 있습니다. [그림의 세 번째 줄](https://github.com/fjvbn2003/mariaduet/blob/91bedd4dd9e0bf916d30250ec70de12c4f19aee3/docs/routing.ko.md#운영자가-정한-서버에만-연결하기)에서 두 서버의 응답을 확인하세요.

[주문과 기존 연결을 확인하고](https://github.com/fjvbn2003/mariaduet/blob/91bedd4dd9e0bf916d30250ec70de12c4f19aee3/docs/operations.ko.md#운영자-승인과-전환) 운영자가 전환을 승인한 뒤에만 양쪽을 `--writer 2`로 바꿉니다. `serve`는 DB에 직접 연결한 앱을 막을 수 없습니다. Duet Lab RC2에 든 mariaduet에는 이 명령이 없습니다.

### 주문 2번이 두 번 들어갔나요?

별도 시험에서 주문 2번을 A에 한 번 보냈습니다. 두 서버에 모두 준비된 거래가 한 건씩 있었는데, 식별자를 대조하니 같은 거래였습니다. [취소와 확정 뒤의 주문 목록](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)을 비교해 보세요. 대기 건수는 두 번 다 0이 됐습니다.

거래 관리자의 결정과 주문 내역, 앱의 응답이 맞는지 확인할 때까지 쓰기를 열지 마세요. [두 호스트에서 `--check-xa`로 확인하는 방법](https://github.com/fjvbn2003/mariaduet/blob/4c70ee63013a94ded590ecb40508100d574ea7a8/docs/xa.ko.md)을 참고하세요. 이 옵션은 RC2 이후에 추가했습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
