## Can a successful commit leave B reading the old row?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=en) · [Start locally](https://github.com/fjvbn2003/pgduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.md)

Read the same row during a replication outage. In the pgduet trial, A accepted `v2` while B still returned `v1`. In a separate PostgreSQL streaming trial with a named synchronous standby and `remote_apply`, the session waited for B. Cancelling that wait produced a warning and exit code 0 while B still read `v1`.

**When to stop**  Pause application writes if either site can still accept conflicting edits. Preserve both rows and the conflict log. Account for every accepted request before choosing a writer.

pgduet can keep both sites writable. A row conflict can discard an entire update. For balances or unique allocations, evaluate a single writer and synchronous replication, including the cost of waiting when B is down.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/postgres.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=pgduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/pgduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 커밋에 성공한 뒤에도 B에서 예전 행이 보일까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/pgduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.ko.md)

복제 단절 중 pgduet의 A는 `v2`를 받았고 B는 `v1`을 반환했습니다. 별도의 PostgreSQL 스트리밍 실험에서는 동기 대기 서버와 `remote_apply`를 지정하자 세션이 B를 기다렸습니다. 대기를 취소하면 경고와 종료 코드 0이 나왔지만 B에는 여전히 `v1`이 있었습니다.

**중단할 때**  양쪽에서 충돌하는 수정이 가능하면 앱 쓰기를 멈추세요. 두 행과 충돌 기록을 보존하고 성공 응답을 보낸 요청을 모두 대조한 뒤 쓰기 경로를 결정하세요.

pgduet은 두 사이트에서 쓰기를 허용합니다. 한 행의 충돌로 수정 한 건 전체가 사라질 수 있습니다. 잔액이나 중복되면 안 되는 할당에는 단일 쓰기 서버와 동기 복제를 검토하세요. B가 중단될 때 얼마나 기다릴 수 있는지도 확인하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/postgres.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=pgduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/pgduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
