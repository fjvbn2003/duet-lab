## A deleted an invoice. B kept its copy.

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=en) · [Start locally](https://github.com/fjvbn2003/couchduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![A has deleted the document. The reviewed copy retains one live document on B.](https://fjvbn2003.github.io/duet-lab/diagrams/couchduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=en&step=1)

We deleted an invoice and made conflicting edits to a different document in CouchDB 3.5.3. Native replication sent the deletion and retained two live branches of the conflict. couchduet kept the document on B. A conflict blocked both writes in the proposed batch.

**When to stop**  Stop if a document has two live revisions or you have yet to settle the deletion policy. Check the revision history and attachment bytes even when the document counts match.

Use native replication to propagate ongoing edits and deletions. Consider couchduet for reviewed copies where B must retain its existing documents. Check retention obligations first.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#couchduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=couchduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/couchduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/couchduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## A에서 지운 청구서가 B에 남았다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/couchduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![A에서 삭제한 문서 한 건이 B의 사본에는 남아 있습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/couchduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=ko&step=1)

CouchDB 3.5.3의 내장 복제는 A에서 지운 청구서를 B에서도 지웠고, 다른 문서에서 충돌한 두 버전은 모두 남겼습니다. couchduet를 쓴 쪽에는 청구서가 남았습니다. 충돌이 생긴 작업은 새 문서를 포함한 두 건 모두 반영되지 않았습니다.

**중단할 때**  같은 문서에 수정본이 두 개 남아 있거나 삭제 정책을 정하지 못했다면 전송을 멈추세요. 문서 수가 같아도 리비전과 첨부 파일의 내용이 다를 수 있습니다.

A에서 지운 문서를 B에서도 지워야 한다면 내장 복제가 맞습니다. B에 이전 사본을 남기는 방식은 보관 기간과 삭제 의무를 확인한 뒤 사용하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#couchduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=couchduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/couchduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/couchduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
