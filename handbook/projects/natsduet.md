## Two mirrors at zero lag disagree on message 2

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=en) · [Start locally](https://github.com/fjvbn2003/natsduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

[![The source has sequences 1, 3, 5 and 6. An existing mirror reports zero lag and still contains sequence 2.](https://fjvbn2003.github.io/duet-lab/diagrams/natsduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=en&step=1)

In the JetStream trial the existing mirror returned 1, 2, 3, 5, 6. The new mirror returned 1, 3, 5, 6. Both reported zero lag. Message 4 arrived and was deleted while B was down. In a separate stream natsduet detected gaps on A and kept only the first three messages.

**When to stop**  If the source has gaps, stop replay. Compare the sequence numbers and bodies of the existing messages, then check how far each consumer has processed the stream.

Start with a mirror for continuous catch-up. Consider natsduet for small streams that start at 1 and have no gaps. Routine expiry can make this approach unsuitable.

[Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/mirrors.md) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/natsduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/natsduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 지연이 0인 두 미러, 2번 메시지는 한쪽에만

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/natsduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

[![원본 순번은 1, 3, 5, 6입니다. 지연이 0인 기존 미러에는 2번도 남아 있습니다.](https://fjvbn2003.github.io/duet-lab/diagrams/natsduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=ko&step=1)

기존 JetStream 미러에는 `1, 2, 3, 5, 6`이, 새 미러에는 `1, 3, 5, 6`이 남았습니다. 두 미러의 지연은 모두 0이었습니다. 2번은 기존 미러가 먼저 받은 뒤 지워졌고, 4번은 B가 멈춘 사이에 들어왔다가 지워졌습니다. 별도 스트림에서 natsduet는 원본의 빈 순번을 확인하고 처음 세 건만 남겼습니다.

**중단할 때**  원본 순번에 빈 구간이 있으면 재전송을 멈추세요. 앞서 받은 메시지의 순번과 본문을 대조하고, 소비자가 어디까지 처리했는지도 따로 확인하세요.

계속 복제할 때는 JetStream 미러를 먼저 검토하세요. natsduet는 1번부터 순번이 이어지는 작은 스트림에 적합합니다. 보관 기한이 지나 메시지가 지워지는 스트림에서는 전송이 막힐 수 있습니다.

[실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/mirrors.ko.md) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/natsduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/natsduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
