## ClickHouse returned error 319 after writing row 2

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=en) · [Start locally](https://github.com/fjvbn2003/clickduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.md)

[![Error 319 leaves IDs 1 and 2 on A while B returns only ID 1.](https://fjvbn2003.github.io/duet-lab/diagrams/clickduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=en&step=1)

The application requested two replicas for an insert. ClickHouse reported `UNKNOWN_STATUS_OF_INSERT`. A already held IDs 1 and 2. B held only ID 1. After the link recovered, B also held both IDs without a retry.

**When to stop**  On error 319, pause automatic retries and keep the original request ID. Check how many rows on each replica have that ID and compare the values. If they differ, preserve both copies until you can explain the discrepancy.

A quorum insert can wait for the other replica and still leave the client uncertain. Choose the write policy before an outage. A Keeper health reply alone cannot confirm that the SQL row was copied.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/attempts.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=clickduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/clickduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/clickduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## ClickHouse 오류 319가 났지만 2번 행은 남았다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/clickduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.ko.md)

[![오류 319 뒤에 A에서 1번과 2번, B에서 1번만 조회됩니다.](https://fjvbn2003.github.io/duet-lab/diagrams/clickduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=ko&step=1)

`insert_quorum=2`로 2번 행을 보냈더니 `UNKNOWN_STATUS_OF_INSERT`가 돌아왔습니다. A에는 이미 1번과 2번이 있었고 B에는 1번만 있었습니다. 연결을 복구하자 다시 보내지 않아도 B에서 두 행이 모두 보였습니다.

**중단할 때**  오류 319가 나면 자동 재시도를 멈추고 처음 보낸 요청 ID를 보존하세요. 두 복제본에서 그 ID로 조회한 행 수와 값이 다르다면 원인을 확인할 때까지 두 사본을 그대로 두세요.

정족수 삽입은 상대 복제본을 기다려도 결과가 불확실할 수 있습니다. 장애 전에 쓰기 정책을 정하세요. Keeper가 정상이라고 응답해도 해당 SQL 행의 복제 여부는 따로 확인해야 합니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/attempts.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=clickduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/clickduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/clickduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
