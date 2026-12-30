## A committed v2. B still reads v1.

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=en) · [Start locally](https://github.com/fjvbn2003/pgduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.md)

[![A reads v2 while B still returns v1 during the replication cut.](https://fjvbn2003.github.io/duet-lab/diagrams/pgduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=en&step=1)

During a replication outage in the pgduet trial, A accepted `v2` while B still returned `v1`. In a separate PostgreSQL streaming trial with a named synchronous standby and `remote_apply`, the session waited for B. Cancelling that wait produced a warning and exit code 0 while B still read `v1`.

**When to stop**  If both sites can still edit the same row, pause application writes. Save both versions and the conflict log. Reconcile each accepted request before choosing a writer.

pgduet can keep both sites writable. A row conflict can discard an entire update. For balances or unique allocations, evaluate a single writer and synchronous replication, including the cost of waiting when B is down.

### Which order is missing?

The app confirmed orders 1 and 3. B has 1 and 2. Both counts are two. [Compare the receipts](https://github.com/fjvbn2003/pgduet/blob/37f1683c0bf5362870ae40542f33aeabfe23f32d/docs/routing.md#two-successes-two-rows-which-order-is-missing) before choosing the copy to keep.

[Preview the rebuild](https://github.com/fjvbn2003/pgduet/blob/37f1683c0bf5362870ae40542f33aeabfe23f32d/README.md#rebuilding-a-node) with `bin/pgduet teardown --purge --dry-run`. Duet Lab RC2 predates this option. If your copy rejects it, stop there.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/postgres.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=pgduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/pgduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/pgduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## A에 커밋한 v2가 B에서는 아직 v1로 보인다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/pgduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.ko.md)

[![복제 연결이 끊겨 A에서는 v2, B에서는 v1이 읽힙니다.](https://fjvbn2003.github.io/duet-lab/diagrams/pgduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=ko&step=1)

pgduet에서 복제를 끊고 A에 `v2`를 커밋한 뒤 B를 조회하니 `v1`이 나왔습니다. 별도의 PostgreSQL 스트리밍 복제 실험에서는 동기 대기 서버를 지정하고 `remote_apply`를 쓰자 세션이 B를 기다렸습니다. 기다리다 취소했을 때 `psql`은 경고를 출력하고 종료 코드 0을 반환했습니다. 그때도 B의 값은 `v1`이었습니다.

**중단할 때**  양쪽에서 같은 행을 고칠 수 있는 상태라면 앱의 쓰기를 멈추세요. 각 DB의 행과 충돌 기록을 보존하고, 앱이 처리한 요청을 모두 대조한 뒤 쓰기 경로를 정하세요.

pgduet은 두 사이트에서 쓰기를 허용합니다. 한 행의 충돌로 수정 한 건 전체가 사라질 수 있습니다. 잔액이나 중복되면 안 되는 할당에는 단일 쓰기 서버와 동기 복제를 검토하세요. B가 중단될 때 얼마나 기다릴 수 있는지도 확인하세요.

### 빠진 주문은 몇 번일까요?

앱이 성공을 알린 주문은 1번과 3번입니다. B에는 1번과 2번이 있습니다. 두 건씩이라는 합계만 보면 놓치기 쉽습니다. [주문 번호를 나란히 놓고 보세요.](https://github.com/fjvbn2003/pgduet/blob/37f1683c0bf5362870ae40542f33aeabfe23f32d/docs/routing.ko.md#같은-두-건인데-왜-한-건이-빠졌을까)

[B를 다시 만들기 전에](https://github.com/fjvbn2003/pgduet/blob/37f1683c0bf5362870ae40542f33aeabfe23f32d/README.ko.md#노드-다시-만들기) `bin/pgduet teardown --purge --dry-run`으로 작업할 두 노드를 확인하세요. Duet Lab RC2에는 이 옵션이 없습니다. 옵션을 모른다는 오류가 나면 여기서 멈추세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/postgres.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=pgduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/pgduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/pgduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
