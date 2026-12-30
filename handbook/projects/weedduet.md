## SeaweedFS heartbeats resumed with 28 files missing

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=en) · [See the four steps](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=en) · [Start locally](https://github.com/fjvbn2003/weedduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/weedduet/blob/main/docs/operations.md)

[![B holds 100 files. Only 72 bodies reached A even though heartbeats advanced.](https://fjvbn2003.github.io/duet-lab/diagrams/weedduet.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=en&step=1)

In a controlled SeaweedFS 3.85 transfer, A received metadata changes but could not read the file bodies. After normal sync resumed, heartbeats worked. A still had 72 of 100 files. B had all 100. The cause of an earlier partition failure with the same counts remains unknown.

**When to stop**  Preserve both sites. Pause writes and sync before inspecting a repair. Compare every path and body with an independent record. Check intentional deletions first. Keep the only surviving copy intact until an operator reviews the scope, direction, byte limit and digest.

Independent filers can accept local uploads during a partition. In a separate single-cluster trial, volume replication with placement `001` refused a new upload while the other volume server was unavailable. Test which outcome your clients can handle.

[Recover 28 test files](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) · [Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#weedduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=weedduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/weedduet.gif)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/weedduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 하트비트가 돌아온 뒤에도 파일 28개가 빠졌다

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=ko) · [단계별 그림 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/weedduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/weedduet/blob/main/docs/operations.ko.md)

[![B의 파일 100개 중 A에 도착한 본문은 72개입니다. 양쪽 하트비트는 계속 갱신됩니다.](https://fjvbn2003.github.io/duet-lab/diagrams/weedduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=ko&step=1)

SeaweedFS 3.85에서 A가 변경 알림은 받지만 파일 본문은 가져오지 못하도록 막았습니다. 동기화를 재개한 뒤 하트비트가 돌아왔는데도 100개 중 A에는 72개만, B에는 100개가 모두 있었습니다. 앞서 실험한 네트워크 단절 때도 같은 숫자가 나왔지만 그때의 원인은 밝혀지지 않았습니다.

**중단할 때**  원본이 한 곳에만 남았다면 그 사본을 보존하세요. 양쪽에서 쓰기와 동기화를 멈추고, 의도한 삭제를 걸러 낸 뒤 파일 경로와 해시를 별도 목록과 대조하세요. 전송 방향과 개수, 총 용량을 확인하기 전에는 복구를 승인하지 마세요.

독립된 두 filer는 단절 중에도 로컬 업로드를 받을 수 있습니다. 별도 단일 클러스터 시험에서 `001` 볼륨 복제는 다른 볼륨 서버가 없을 때 새 업로드를 거부했습니다. 앱이 어느 결과를 감당할 수 있는지 먼저 시험하세요.

[28개 파일 복구 훈련](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) · [실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#weedduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=weedduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [짧은 GIF 보기](https://fjvbn2003.github.io/duet-lab/animations/weedduet.ko.gif)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/weedduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
