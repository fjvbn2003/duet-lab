## The image tag moved after approval

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=en) · [Start locally](https://github.com/fjvbn2003/ociduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![The source tag moved to D2. B still names B0. The reviewed digest was D1.](https://fjvbn2003.github.io/duet-lab/diagrams/ociduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=en&step=1)

In the registry trial, Skopeo using tag names copied the newly tagged image over the tag on B. Using digests at both ends preserved that tag and copied the reviewed image. ociduet rejected the old plan and required a new approval.

**When to stop**  If the tag points elsewhere, keep the original digest. Check each platform manifest, configuration and layer from B. A working image on one CPU architecture leaves the others unverified.

Skopeo with digests can be enough for a direct copy. Choose ociduet to review a specific transfer and check its contents on B. Verify signatures and related artifacts separately.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#ociduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=ociduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/ociduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/ociduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 검토를 마친 태그가 다른 이미지를 가리켰다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/ociduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![원본 태그가 D2로 바뀌고 B의 태그는 B0을 가리킵니다. 검토한 원본은 D1입니다.](https://fjvbn2003.github.io/duet-lab/diagrams/ociduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=ko&step=1)

같은 태그가 다른 이미지를 가리킨 뒤 Skopeo에 태그 이름으로 복사를 요청했더니 B의 태그도 바뀌었습니다. 양쪽에 다이제스트를 지정하자 B의 태그를 그대로 두고 검토한 이미지를 복사할 수 있었습니다. ociduet는 이전 계획을 거부하고 새 승인을 요구했습니다.

**중단할 때**  검토한 뒤 태그가 바뀌었다면 복사를 멈추고 원래 다이제스트를 보존하세요. B에서 플랫폼별 매니페스트와 설정, 레이어를 확인하세요. 한 CPU에서 실행한 결과만으로는 다른 아키텍처의 이미지를 검증할 수 없습니다.

한 번 복사하는 작업에는 다이제스트를 지정한 Skopeo만으로 충분할 수 있습니다. ociduet는 건별로 승인하고 B의 내용을 대조할 때 유용합니다. 서명과 관련 아티팩트는 별도로 확인하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#ociduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=ociduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/ociduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/ociduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
