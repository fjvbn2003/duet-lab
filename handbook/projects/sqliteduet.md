## Can a healthy backup miss an order?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=en) · [Start locally](https://github.com/fjvbn2003/sqliteduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

Take a snapshot with order 42, then add order 43. Take a second snapshot. Each restored copy opens cleanly and passes [PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) with `ok`. Which orders survived? `SELECT id FROM orders ORDER BY id` returned `42` in the first file and `42, 43` in the next. [Restore both orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) on one computer before trying the [two-host drill](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer).

**When to stop**  If B receives a valid receipt from an earlier request, reject the old snapshot for this request. Restore to a new file and compare its rows with an independent record. Keep A isolated until an operator approves the recovery.

Use sqliteduet for a snapshot B explicitly requested. If an order could appear and disappear between snapshots, compare a continuous history such as Litestream.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/sqlite.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=sqliteduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/sqliteduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 무결성 검사에 통과한 백업에도 주문이 빠질까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/sqliteduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

주문 42를 백업한 뒤 43을 추가합니다. 한 번 더 백업합니다. 복원한 두 파일 모두 정상적으로 열리고 구조를 검사하는 [PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) 결과도 `ok`입니다. 어떤 주문이 남았을까요? `SELECT id FROM orders ORDER BY id`로 조회하니 첫 파일은 `42`, 다음 파일은 `42, 43`을 반환했습니다. 먼저 한 컴퓨터에서 [주문 두 건을 복원](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)한 뒤 [두 호스트 실습](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)으로 넘어가세요.

**중단할 때**  B가 받은 인증 기록이 이전 요청의 것이라면 이번 요청에서 거부하세요. 새 파일에 복원하고 독립된 장부와 주문을 대조합니다. 운영자가 복구를 승인할 때까지 A의 격리를 유지하세요.

B가 이번에 요청한 사본을 확인하려면 sqliteduet을 살펴보세요. 두 백업 사이에 생겼다 지워진 주문까지 필요하다면 Litestream처럼 변경 이력을 계속 남기는 방식과 비교하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/sqlite.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=sqliteduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/sqliteduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
