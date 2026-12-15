## Which of 128 successful SETs reached B?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=en) · [Start locally](https://github.com/fjvbn2003/valkeyduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/operations.md)

With append-only files enabled, A replied OK to 128 SETs. The second batch of 64 ran during a replication outage. A then stopped. B held 64 keys and an isolated copy of A held all 128. After the original link and roles were restored, both held all 128.

**When to stop**  If the old writer is unreachable, preserve both disks and keep B read-only. Check accepted keys, values and unconfirmed writes. A recent replica heartbeat cannot establish a bound on missing writes.

Decide whether the application requires a successful SET, a replica acknowledgement or an AOF sync on each side. Record the corresponding replies on the same connection. valkeyduet leaves a role change to the operator.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=valkeyduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/valkeyduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 성공한 SET 128건 중 B까지 도착한 것은 몇 건일까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/valkeyduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/operations.ko.md)

AOF를 켠 실험에서 A는 SET 128건 모두에 OK를 보냈습니다. 뒤의 64건은 복제가 끊긴 동안 들어왔고 이어서 A가 멈췄습니다. B에는 64건, 격리한 A의 사본에는 128건이 있었습니다. 기존 역할을 유지한 채 연결을 복구하자 양쪽에 128건 모두 남았습니다.

**중단할 때**  기존 쓰기 서버에 접근할 수 없다면 두 디스크를 보존하고 B는 읽기 전용으로 유지하세요. 성공한 키와 값, 결과가 불확실한 요청을 대조하세요. 최근 하트비트만으로 누락 건수의 상한을 알 수 없습니다.

앱에 필요한 성공 기준이 SET 성공인지, 복제본의 수신인지, 양쪽 AOF 동기화인지 정하세요. 같은 연결에서 받은 응답을 기록합니다. 역할 변경은 운영자가 결정합니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/confirmations.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=valkeyduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/valkeyduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
