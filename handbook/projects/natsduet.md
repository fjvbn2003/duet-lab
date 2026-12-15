## Why did only one mirror keep message 2?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=en) · [Start locally](https://github.com/fjvbn2003/natsduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

Read the sequence lists in the JetStream trial. The existing mirror returned 1, 2, 3, 5, 6. The new mirror returned 1, 3, 5, 6. Both reported zero lag. Message 4 arrived and was deleted while B was down.

**When to stop**  natsduet found a gap on A and kept 1, 2, 3 on B. Check every earlier sequence and payload before appending anything. Verify consumer state separately before processing resumes.

Start with a mirror for continuous catch-up. Consider natsduet for small streams that start at 1 and have no gaps. Routine expiry can make this approach unsuitable.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/mirrors.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/natsduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 지연이 0인 미러 두 개 중 한쪽만 왜 메시지 2를 가지고 있을까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/natsduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

JetStream 실험에서 기존 미러에는 1, 2, 3, 5, 6이, 새 미러에는 1, 3, 5, 6이 있었습니다. 두 미러의 지연은 0이었습니다. B가 멈춘 사이에 메시지 4가 들어왔다가 삭제됐습니다.

**중단할 때**  natsduet은 A에서 순번이 빈 것을 발견하고 B에 1, 2, 3을 그대로 남겼습니다. 앞선 메시지의 순번과 본문을 모두 확인한 뒤에만 이어 쓰세요. 처리를 재개하기 전에 소비자 상태도 따로 확인합니다.

지속적으로 복제하려면 미러부터 검토하세요. natsduet은 1부터 순번이 이어지는 작은 스트림에 적합합니다. 일상적으로 만료되는 스트림에서는 전송이 막힐 수 있습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/mirrors.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/natsduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
