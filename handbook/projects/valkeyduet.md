## 128 successful SETs, 64 keys on the replica

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=en) · [Start locally](https://github.com/fjvbn2003/valkeyduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/operations.md)

[![The isolated copy of A has 128 keys. B contains only the first 64.](https://fjvbn2003.github.io/duet-lab/diagrams/valkeyduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=en&step=1)

With append-only files enabled, A replied OK to 128 SETs. The second batch of 64 ran during a replication outage. A then stopped. B held 64 keys and an isolated copy of A held all 128. After the original link and roles were restored, both held all 128.

**When to stop**  If the old writer is unreachable, preserve both disks and keep B read-only. Check each acknowledged key and value. Record requests with unknown outcomes separately. A recent heartbeat cannot bound the number of missing writes.

Decide whether the application requires a successful SET, a replica acknowledgement or an AOF sync on each side. Record the corresponding replies on the same connection. valkeyduet leaves a role change to the operator.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=valkeyduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/valkeyduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/valkeyduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## SET은 128건 성공했는데 복제본에는 키가 64개뿐이다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/valkeyduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/operations.ko.md)

[![격리한 A의 사본에는 키 128개가 있고 B에는 처음 64개만 남았습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/valkeyduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=ko&step=1)

AOF를 켠 실험에서 A는 SET 128건 모두에 OK를 보냈습니다. 뒤의 64건은 복제가 끊긴 동안 들어왔고 이어서 A가 멈췄습니다. B에는 64건, 격리한 A의 사본에는 128건이 있었습니다. 기존 역할을 유지한 채 연결을 복구하자 양쪽에 128건 모두 남았습니다.

**중단할 때**  기존 쓰기 서버에 접근할 수 없다면 두 디스크를 보존하고 B를 읽기 전용으로 두세요. 성공 응답을 받은 키와 값을 하나씩 대조하고 결과를 모르는 요청도 따로 남기세요. 하트비트만으로는 몇 건이 빠졌는지 알 수 없습니다.

앱에 필요한 성공 기준이 SET 성공인지, 복제본의 수신인지, 양쪽 AOF 동기화인지 정하세요. 같은 연결에서 받은 응답을 기록합니다. 역할 변경은 운영자가 결정합니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=valkeyduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/valkeyduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/valkeyduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
