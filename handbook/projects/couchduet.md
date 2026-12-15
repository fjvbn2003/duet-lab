## Should a deleted invoice disappear from B?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=en) · [Start locally](https://github.com/fjvbn2003/couchduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

Follow a deletion and a conflicting edit in the CouchDB 3.5.3 experiment. Native replication sent the deletion and retained two live branches of the conflict. couchduet kept the document on B. A conflict blocked both writes in the proposed batch.

**When to stop**  A matching document count can hide a different revision or attachment. Inspect the open revisions and attachment bytes. Resolve the intended deletion policy before approving another transfer.

Use native replication to propagate ongoing edits and deletions. Consider couchduet for reviewed copies where B must retain its existing documents. Check retention obligations first.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#couchduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=couchduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/couchduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## A에서 지운 청구서를 B에도 남겨야 할까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/couchduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

CouchDB 3.5.3에서 문서를 지우고 서로 다른 수정본을 만들었습니다. 기본 복제는 삭제를 전달했고 충돌한 두 버전을 모두 보존했습니다. couchduet은 B의 문서를 남겼고, 충돌이 있는 묶음에서는 두 건 모두 반영을 보류했습니다.

**중단할 때**  문서 수가 같아도 버전이나 첨부 파일은 다를 수 있습니다. 남은 리비전과 첨부 파일의 실제 바이트를 확인하세요. 삭제 요청을 어디까지 반영할지 정한 뒤 새 전송을 승인하세요.

변경과 삭제를 계속 전파하려면 기본 복제부터 검토하세요. B에 있는 문서를 보존하고 복사 계획을 직접 승인하려면 couchduet을 살펴보세요. 먼저 보관 정책을 확인하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#couchduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=couchduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/couchduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
