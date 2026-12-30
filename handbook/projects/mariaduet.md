## B has v2 in the relay log and v1 in the table

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en) · [Start locally](https://github.com/fjvbn2003/mariaduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.md)

[![B has acknowledged two writes but still reads v1, one transaction behind A.](https://fjvbn2003.github.io/duet-lab/diagrams/mariaduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en&step=1)

In a MariaDB 11.8.10 lab we enabled [semi-synchronous replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication) and paused only the SQL thread on B. B acknowledged receipt of `v2` after flushing it to the relay log. The receipt count rose from 1 to 2. Waiting for its GTID returned `-1` and the query still showed `v1`. After applying the transaction, B also showed `v2`.

**When to stop**  Keep reads off B until it has applied the required GTID. Capture the ID on the connection that made the write and check the actual row on B. Isolate the old writer before changing roles.

Choose mariaduet for operator-reviewed GTID recovery. If success must mean that a majority agreed, evaluate a quorum design and the effect of losing one of two service nodes.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 릴레이 로그에는 v2, SELECT 결과는 v1

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/mariaduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.ko.md)

[![두 번째 변경을 수신한 B에서 아직 v1만 읽힙니다. A의 마지막 쓰기는 v2입니다.](https://fjvbn2003.github.io/duet-lab/diagrams/mariaduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko&step=1)

MariaDB 11.8.10에서 [반동기 복제](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication)를 별도로 켜고 B의 SQL 스레드만 멈췄습니다. B가 `v2`를 릴레이 로그에 쓰고 디스크에 반영하자 수신 확인 횟수가 1에서 2로 늘었습니다. 그때 GTID 대기 결과는 `-1`이었고 조회 결과에는 `v1`만 있었습니다. SQL 스레드를 다시 시작한 뒤 B에서도 `v2`가 읽혔습니다.

**중단할 때**  B에 필요한 GTID가 반영되기 전에는 조회를 넘기지 마세요. 쓰기에 사용한 연결에서 GTID를 얻고 B에서 실제 행도 조회하세요. 쓰기 서버를 바꿀 때는 기존 서버를 먼저 격리하세요.

GTID와 데이터를 운영자가 직접 확인하고 복구하려면 mariaduet을 살펴보세요. 성공 응답에 과반 동의가 필요하다면 정족수 구성과 두 노드 중 한 대를 잃을 때의 영향을 검토하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
