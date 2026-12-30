## One conflict stopped a second key from copying

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=en) · [Start locally](https://github.com/fjvbn2003/s3duet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![A has a new key. B received none of it because another key conflicted in the reviewed batch.](https://fjvbn2003.github.io/duet-lab/diagrams/s3duet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=en&step=1)

In a three-key RustFS test, rclone copy with `--immutable` refused to replace the conflicting object but added the new key. s3duet held back the new key as well. The operator had to resolve the conflict and review a fresh plan.

**When to stop**  On a disposable bucket, try to create the same key twice with a conditional write. If the second write succeeds or the first body changes, stop. Compare bytes, metadata and zero-length objects in the approved prefix.

Use a mirror when updates or deletions should propagate. Consider s3duet for an append-only archive. A successful check of a prefix says nothing about the rest of the bucket.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#s3duet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=s3duet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/s3duet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/s3duet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 키 하나가 충돌하자 새 파일도 복사되지 않았다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=ko) · [시작하기](https://github.com/fjvbn2003/s3duet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![A에 새 키 하나가 있습니다. 다른 키가 충돌해 검토 대상이 보류됐고 B에는 새 키가 없습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/s3duet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=ko&step=1)

RustFS에서 키 세 개로 비교했습니다. `rclone copy --immutable`은 내용이 다른 기존 객체를 덮어쓰지 않고 새 키를 추가했습니다. s3duet는 복사 작업을 통째로 보류했습니다. 운영자가 충돌을 해결하고 새 계획을 승인한 뒤에야 새 키가 복사됐습니다.

**중단할 때**  시험용 버킷에서 조건부 쓰기로 같은 키를 두 번 생성해 보세요. 두 번째 생성에 성공하거나 첫 객체가 바뀌면 그 환경에서 복사를 중단하세요. 승인한 접두사 아래의 본문과 메타데이터를 대조할 때는 크기가 0인 객체도 포함하세요.

수정과 삭제까지 전달하려면 미러를, 새 객체만 받는 보관소에는 s3duet를 검토하세요. 접두사 하나만 검사했다면 다른 경로의 객체는 확인하지 않은 상태입니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#s3duet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=s3duet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/s3duet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/s3duet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
