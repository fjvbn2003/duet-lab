## Should a conflicting key block a new object?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=en) · [Start locally](https://github.com/fjvbn2003/s3duet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

In a three-key RustFS test, rclone copy with `--immutable` refused to replace the conflicting object but added the new key. s3duet held back the new key as well. The operator had to resolve the conflict and review a fresh plan.

**When to stop**  On a disposable bucket, try to create the same key twice with a conditional write. If the second write succeeds or the first body changes, stop. Compare bytes, metadata and zero-length objects in the approved prefix.

Use a mirror when updates or deletions should propagate. Consider s3duet for an append-only archive. A successful check of a prefix says nothing about the rest of the bucket.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#s3duet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=s3duet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/s3duet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 키 하나가 충돌하면 새 객체도 보류해야 할까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=ko) · [시작하기](https://github.com/fjvbn2003/s3duet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

RustFS에서 키 세 개로 비교했습니다. rclone copy에 `--immutable`을 지정하자 기존 객체를 덮어쓰지 않고 새 키를 추가했습니다. s3duet은 새 키도 보류했습니다. 운영자가 충돌을 해결하고 새 계획을 검토한 뒤에야 추가할 수 있었습니다.

**중단할 때**  일회용 버킷에서 같은 키를 조건부 쓰기로 두 번 생성해 보세요. 두 번째 생성이 성공하거나 첫 객체의 본문이 바뀌면 중단합니다. 승인한 접두사 안에서 빈 객체, 본문과 메타데이터를 대조하세요.

수정과 삭제를 함께 전달하려면 미러를 검토하세요. 추가만 허용하는 보관소라면 s3duet을 살펴보세요. 접두사 하나의 검사 결과를 버킷 전체에 적용할 수는 없습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#s3duet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=s3duet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/s3duet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
