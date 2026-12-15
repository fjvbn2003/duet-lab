## Should you retry ClickHouse error 319?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=en) · [Start locally](https://github.com/fjvbn2003/clickduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.md)

The application requested two replicas for an insert. ClickHouse reported `UNKNOWN_STATUS_OF_INSERT`. A already held IDs 1 and 2. B held only ID 1. After the link recovered, B also held both IDs without a retry.

**When to stop**  Keep the original request ID. Query each side for that ID and compare the row count and payload. If you cannot account for the insert, pause retries and preserve the two copies for review.

A quorum insert can wait for the other replica and still leave the client uncertain. Choose the write policy before an outage. A Keeper health reply alone cannot confirm that the SQL row was copied.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/attempts.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=clickduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/clickduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## ClickHouse 오류 319가 나면 바로 다시 넣어도 될까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/clickduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.ko.md)

두 복제본의 확인을 요청한 삽입에서 `UNKNOWN_STATUS_OF_INSERT`가 돌아왔습니다. A에는 이미 ID 1과 2가 있었고 B에는 1만 있었습니다. 연결을 복구하자 재시도 없이 B에도 두 ID가 모두 나타났습니다.

**중단할 때**  원래 요청 ID를 유지하세요. 양쪽에서 그 ID를 조회하고 행 수와 내용을 비교하세요. 삽입 결과를 확정할 수 없다면 재시도를 보류하고 두 사본을 검토할 수 있게 보존합니다.

정족수 삽입은 상대 복제본을 기다려도 결과가 불확실할 수 있습니다. 장애 전에 쓰기 정책을 정하세요. Keeper가 정상이라고 응답해도 해당 SQL 행의 복제 여부는 따로 확인해야 합니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/attempts.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=clickduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/clickduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
