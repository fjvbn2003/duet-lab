## Order 43 is missing from a valid backup

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en) · [Start locally](https://github.com/fjvbn2003/sqliteduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![The file passes integrity_check. A contains orders 42 and 43, but only 42 is readable from the first restore.](https://fjvbn2003.github.io/duet-lab/diagrams/sqliteduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1)

Take a snapshot with order 42, then add order 43. Take a second snapshot. Each restored copy opens cleanly and passes [PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check) with `ok`. `SELECT id FROM orders ORDER BY id` returned `42` in the first file and `42, 43` in the next. [Restore both orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) on one computer before trying the [two-host drill](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer).

**When to stop**  If the receipt belongs to an earlier request, reject that snapshot. Restore the new one to a separate path and compare it with the order log. On a live pair, keep the old writer isolated until an operator approves recovery.

Use sqliteduet for a snapshot B explicitly requested. If an order could appear and disappear between snapshots, compare a continuous history such as Litestream.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/sqlite.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=sqliteduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/sqliteduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/sqliteduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 무결성 검사를 통과한 백업에 주문 43번이 없다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/sqliteduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![파일 무결성 검사는 통과합니다. A에는 주문 42번과 43번이 있고 첫 복원 파일에는 42번만 있습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/sqliteduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1)

주문 42번을 저장한 직후와 43번을 받은 뒤에 각각 백업했습니다. 두 파일을 복원하니 [PRAGMA integrity_check](https://www.sqlite.org/pragma.html#pragma_integrity_check)는 모두 `ok`였습니다. `SELECT id FROM orders ORDER BY id`의 결과는 첫 파일에서 `42`, 두 번째 파일에서 `42, 43`이었습니다. 한 컴퓨터에서 [주문 두 건을 복원](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)한 뒤 [두 호스트 실습](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)으로 넘어갈 수 있습니다.

**중단할 때**  백업 확인서의 요청 ID가 이번 요청과 다르면 그 파일로 복구하지 마세요. 새 백업을 다른 경로에 복원하고 앱이 기록한 주문과 대조하세요. 실제 서버 두 대를 쓰는 경우 운영자가 복구를 승인할 때까지 기존 쓰기 서버를 격리하세요.

sqliteduet는 B가 요청한 백업과 받은 파일이 일치하는지 검사합니다. 두 백업 사이에 생겼다가 지워진 주문도 추적해야 한다면 Litestream처럼 변경 이력을 계속 남기는 방식과 비교하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/sqlite.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=sqliteduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/sqliteduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/sqliteduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
