## Can a learner take over after the voter stops?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=en) · [Start locally](https://github.com/fjvbn2003/etcdduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/etcdduet/blob/main/docs/operations.md)

Compare two voters with one voter A and one learner B. In our two-voter test a single loss stopped writes. With a learner, A kept writing while B was down. After we cut replication and stopped A in a separate Rocky Linux test, 228 of 487 acknowledged writes were absent on B.

**When to stop**  A learner cannot elect itself. Keep writes closed when A cannot be isolated or the required revision is missing. Preserve both original data directories and review an isolated snapshot. Recheck leases, watches and cached state before bringing applications back.

Use this layout only when losing A can stop the service. If writes must continue after either node fails, a two-node layout cannot provide that majority. This drill never promotes B automatically.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#etcdduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=etcdduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/etcdduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 투표자가 멈추면 학습자가 서비스를 이어받을 수 있을까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/etcdduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/etcdduet/blob/main/docs/operations.ko.md)

투표자 두 대로 시험했을 때는 한 대만 멈춰도 쓰기가 중단됐습니다. 투표자 A와 학습자 B를 둔 경우에는 B가 멈춰도 A가 계속 쓸 수 있었습니다. 별도 Rocky Linux 시험에서 복제를 끊고 A를 중단하자 성공한 쓰기 487건 중 228건이 B에 없었습니다.

**중단할 때**  학습자는 스스로 리더가 될 수 없습니다. A를 격리할 수 없거나 필요한 리비전이 빠졌다면 쓰기를 열지 마세요. 양쪽 원본 디렉터리를 보존하고 격리된 스냅샷을 검토하세요. 앱을 다시 연결하기 전에 임대, 변경 구독과 캐시도 확인합니다.

A를 잃었을 때 서비스를 멈출 수 있어야 합니다. 어느 한쪽을 잃어도 계속 쓸 수 있는 과반 합의는 이 두 노드 구성에서 제공할 수 없습니다. B는 자동 승격되지 않습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#etcdduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=etcdduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/etcdduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
