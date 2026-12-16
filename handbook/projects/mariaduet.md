## B acknowledged the transaction. Can the application read it?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=en) · [Start locally](https://github.com/fjvbn2003/mariaduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.md)

In a MariaDB 11.8.10 lab we enabled [semi-synchronous replication](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication) and paused only the SQL thread on B. B acknowledged receipt of `v2` after flushing it to the relay log. The receipt count rose from 1 to 2. Waiting for its GTID returned `-1` and the query still showed `v1`. After applying the transaction, B also showed `v2`.

**When to stop**  If the required GTID has not been applied, hold traffic. Check the transaction ID captured on the same writing connection and read the actual rows on B. Isolate the earlier writer before any role change.

Choose mariaduet for operator-reviewed GTID recovery. If success must mean that a majority agreed, evaluate a quorum design and the effect of losing one of two service nodes.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## B가 트랜잭션 수신을 확인하면 앱에서도 읽을 수 있을까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/mariaduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.ko.md)

MariaDB 11.8.10 실험에서만 [반동기 복제](https://mariadb.com/docs/server/ha-and-performance/standard-replication/semisynchronous-replication)를 켜고 B의 SQL 스레드만 멈췄습니다. B가 `v2`를 릴레이 로그에 기록하고 디스크에 반영한 뒤 수신 확인 횟수가 1에서 2로 늘었습니다. 그러나 GTID 대기 결과는 `-1`이었고 조회 결과에는 `v1`만 있었습니다. 반영을 재개한 뒤 B에서 `v2`도 읽혔습니다.

**중단할 때**  필요한 GTID가 반영되기 전에는 트래픽을 넘기지 마세요. 쓰기에 사용한 연결에서 얻은 GTID를 확인하고 B의 실제 행을 읽으세요. 역할을 바꾸기 전에 기존 쓰기 서버를 격리합니다.

GTID와 데이터를 운영자가 직접 확인하고 복구하려면 mariaduet을 살펴보세요. 성공 응답에 과반 동의가 필요하다면 정족수 구성과 두 노드 중 한 대를 잃을 때의 영향을 검토하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=mariaduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
