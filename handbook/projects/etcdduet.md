## The etcd learner was missing 228 writes

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=en) · [Start locally](https://github.com/fjvbn2003/etcdduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/etcdduet/blob/main/docs/operations.md)

[![The client logged 487 successful writes. The learner matched 259. Another 228 remain missing.](https://fjvbn2003.github.io/duet-lab/diagrams/etcdduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=en&step=1)

With two voters, losing either host stopped writes. With a learner, A kept writing while B was down. After we cut replication and stopped A in a separate Rocky Linux test, 228 of 487 acknowledged writes were absent on B.

**When to stop**  A learner cannot elect itself. Keep writes closed when A cannot be isolated or the required revision is missing. Preserve both original data directories and review an isolated snapshot. Recheck leases, watches and cached state before bringing applications back.

Use this layout only when losing A can stop the service. If writes must continue after either node fails, a two-node layout cannot provide that majority. This drill never promotes B automatically.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#etcdduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=etcdduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/etcdduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/etcdduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## etcd 학습자에 남지 않은 쓰기 228건

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/etcdduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/etcdduet/blob/main/docs/operations.ko.md)

[![성공한 쓰기 487건 중 학습자 B에서 확인한 259건을 제외한 228건이 누락됐습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/etcdduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=ko&step=1)

투표자 두 대로 시험했을 때는 한 대만 멈춰도 쓰기가 중단됐습니다. 투표자 A와 학습자 B를 둔 경우에는 B가 멈춰도 A가 계속 쓸 수 있었습니다. 별도 Rocky Linux 시험에서 복제를 끊고 A를 중단하자 성공한 쓰기 487건 중 228건이 B에 없었습니다.

**중단할 때**  A를 격리할 수 없거나 필요한 리비전이 B에 없다면 쓰기를 재개하지 마세요. 두 데이터 디렉터리를 보존하고 격리된 환경에서 스냅샷을 확인하세요. 앱을 다시 연결하기 전에는 리스(lease), 변경 구독(watch), 캐시도 점검하세요.

투표권이 있는 A가 멈추면 서비스도 멈출 수 있어야 합니다. 두 노드로는 어느 한쪽이든 고장 나도 항상 과반을 유지할 수 없습니다. 학습자 B는 자동으로 승격되지 않습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#etcdduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=etcdduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/etcdduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/etcdduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
