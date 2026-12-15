## Can a green heartbeat hide 28 missing files?

[Try the browser drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=en) · [Start locally](https://github.com/fjvbn2003/weedduet/blob/main/README.md) · [Tested versions](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Operations](https://github.com/fjvbn2003/weedduet/blob/main/docs/operations.md)

In a controlled SeaweedFS 3.85 transfer, A received metadata changes but could not read the file bodies. After normal sync resumed, heartbeats worked. A still had 72 of 100 files. B had all 100. The cause of an earlier partition failure with the same counts remains unknown.

**When to stop**  Preserve both sites. Pause writes and sync before inspecting a repair. Compare every path and body with an independent record. Check intentional deletions first. Keep the only surviving copy intact until an operator reviews the scope, direction, byte limit and digest.

Independent filers can accept local uploads during a partition. In a separate single-cluster trial, volume replication with placement `001` refused a new upload while the other volume server was unavailable. Test which outcome your clients can handle.

[Recover 28 test files](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) · [Read the experiment](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.md#weedduet) · [Compare options](https://fjvbn2003.github.io/duet-lab/compare.html?tool=weedduet&lang=en) · [Recovery checks](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

[Team exercise](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Pilot) · [Contribute](https://github.com/fjvbn2003/weedduet/blob/main/CONTRIBUTING.md) · [Duet Lab Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

---

## 하트비트가 정상인데 파일 28개가 빠질 수 있을까요?

[브라우저 실습](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=ko) · [시작하기](https://github.com/fjvbn2003/weedduet/blob/main/README.ko.md) · [시험한 버전](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [운영 절차](https://github.com/fjvbn2003/weedduet/blob/main/docs/operations.ko.md)

SeaweedFS 3.85에서 A가 변경 기록은 받아도 파일 본문을 읽을 수 없게 만든 실험입니다. 정상 동기화를 재개하자 하트비트가 회복됐습니다. 하지만 100개 중 A에는 72개, B에는 100개가 있었습니다. 앞선 단절 시험에서도 같은 개수가 관측됐지만 당시 원인은 확인되지 않았습니다.

**중단할 때**  두 사이트를 보존하세요. 쓰기와 동기화를 멈춘 뒤 복구 미리보기를 검토합니다. 독립된 기록과 모든 경로 및 본문을 대조하고 의도한 삭제부터 확인하세요. 운영자가 범위, 방향, 바이트 한도와 해시를 확인하기 전에 유일한 사본을 지우면 안 됩니다.

독립된 두 filer는 단절 중에도 로컬 업로드를 받을 수 있습니다. 별도 단일 클러스터 시험에서 `001` 볼륨 복제는 다른 볼륨 서버가 없을 때 새 업로드를 거부했습니다. 앱이 어느 결과를 감당할 수 있는지 먼저 시험하세요.

[28개 파일 복구 훈련](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md) · [실험 기록](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/compare.ko.md#weedduet) · [대안 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=weedduet&lang=ko) · [복구 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)

[도입 시험](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pilot-KO) · [기여 안내](https://github.com/fjvbn2003/weedduet/blob/main/CONTRIBUTING.ko.md) · [전체 Wiki](https://github.com/fjvbn2003/duet-lab/wiki)
