## B kept a branch that A deleted

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en) · [Start locally](https://github.com/fjvbn2003/gitduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![A deleted the branch named retired. B still has that name after a reviewed update.](https://fjvbn2003.github.io/duet-lab/diagrams/gitduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en&step=1)

The Git mirror and the reviewed update both advanced `main`. The mirror propagated a branch deletion and a tag move. gitduet retained the branch on B and refused the tag change.

**When to stop**  Pause the entire update if a tag moves or a branch diverges. Keep both histories, compare the object IDs and test a clone from B. Review a fresh plan whenever either side changes.

A mirror fits a copy that must match the current refs. Choose gitduet when B should retain branches and tags. Inventory issues, LFS objects and other hosting data separately.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#gitduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=gitduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/gitduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/gitduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## A에서 지운 브랜치가 B에 남은 이유

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/gitduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![A에서는 retired 브랜치를 지웠지만 검토한 갱신을 적용한 B에는 그 이름이 남았습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/gitduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko&step=1)

두 방식 모두 `main`을 최신 커밋으로 옮겼습니다. Git 미러는 `retired` 브랜치 삭제와 `stable` 태그 이동까지 반영했습니다. gitduet는 B에 `retired`를 남겼고, `stable`을 옮기자 다음 갱신을 거부했습니다.

**중단할 때**  태그가 다른 커밋을 가리키거나 브랜치 이력이 갈라졌다면 갱신을 멈추세요. 양쪽 이력을 보존하고 객체 ID를 대조한 뒤 B에서 새로 복제해 보세요. 한쪽이라도 바뀌었다면 계획을 다시 검토하세요.

현재 참조를 그대로 맞추려면 미러가 적합합니다. B의 브랜치와 태그를 보존하려면 gitduet을 살펴보세요. 이슈와 LFS 객체 등은 별도로 관리하세요.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#gitduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=gitduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/gitduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/gitduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
