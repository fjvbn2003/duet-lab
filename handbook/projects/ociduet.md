## Which image would you deploy after a tag moves?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=en) · [Start locally](https://github.com/fjvbn2003/ociduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

In the registry trial, Skopeo using tag names copied the newly tagged image over the tag on B. Using digests at both ends preserved that tag and copied the reviewed image. ociduet rejected the old plan and required a new approval.

**When to stop**  If the tag points elsewhere, keep the original digest. Check each platform manifest, configuration and layer from B. A working image on one CPU architecture leaves the others unverified.

Skopeo with digests can be enough for a direct copy. Choose ociduet to review a specific transfer and check its contents on B. Verify signatures and related artifacts separately.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#ociduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=ociduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/ociduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 태그가 바뀐 뒤 어떤 이미지를 배포하게 될까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/ociduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

레지스트리 실험에서 Skopeo에 태그 이름을 주자 B의 태그도 새 이미지로 이동했습니다. 양쪽에 다이제스트를 지정하면 B의 태그를 보존하면서 검토한 이미지를 복사했습니다. ociduet은 오래된 계획을 거부하고 새 승인을 요구했습니다.

**중단할 때**  태그가 다른 이미지를 가리키면 원래 다이제스트를 보존하세요. B에서 각 플랫폼의 매니페스트와 설정, 레이어를 확인하세요. 한 CPU 아키텍처에서 실행에 성공해도 다른 플랫폼은 여전히 미확인입니다.

검토한 이미지를 바로 복사할 때는 다이제스트를 지정한 Skopeo로 충분할 수 있습니다. 개별 전송을 승인하고 B의 내용을 대조하려면 ociduet을 살펴보세요. 서명과 관련 산출물은 별도로 확인합니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#ociduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=ociduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/ociduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
