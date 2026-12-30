## 주문 43번이 빠진 백업

주문 42번을 백업하고 43번을 받았습니다. 첫 복원본은 무결성 검사를 통과했지만 42번만 담고 있었습니다.

[두 백업 비교](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1) · [여섯 엔진의 복제 실험](https://fjvbn2003.github.io/duet-lab/?lang=ko) · [주문 재시도 실험](https://fjvbn2003.github.io/duet-lab/orders.html?lang=ko)

[두 사람이 교대할 때 확인할 다섯 가지 기록](https://fjvbn2003.github.io/duet-lab/shift.html?lang=ko) · 문제와 해설을 한 장씩 인쇄할 수 있습니다.

## A valid backup without order 43

We backed up order 42 and then accepted order 43. The first restore passed its integrity check. It contained just order 42.

[Compare snapshots](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1) · [Replay a partition on six engines](https://fjvbn2003.github.io/duet-lab/) · [Retry an order](https://fjvbn2003.github.io/duet-lab/orders.html)

[Five records to check at handover](https://fjvbn2003.github.io/duet-lab/shift.html?lang=en) · Print one sheet of questions and a second with answers.

[ZIP 받기와 확인](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko) · [Download and verify](https://fjvbn2003.github.io/duet-lab/download.html?lang=en) · [v0.1.0-rc.2 · 평가판 / Evaluation](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) · [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip)

| 한국어 | English |
| --- | --- |
| [주문 두 건 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO) | [Restore two orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) |
| [그림으로 보는 복구 사례 12개](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills-KO) | [12 illustrated recovery cases](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills) |
| [도구 12개 비교하기](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool-KO) | [Choose one of 12 tools](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool) |
| [시험한 버전과 업그레이드 점검](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) | [Check versions before an upgrade](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) |
| [설치·업데이트·롤백](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO) | [Install and roll back](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout) |
| [두 서버에서 SQLite 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO) | [Restore SQLite across hosts](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer) |
| [장애 시 쓰기 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) | [Decide when to resume writes](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions) |
| [누락·중복·불확실한 요청](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO) | [Find gaps and uncertain writes](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data) |
| [관측과 운영 도입 기준](https://github.com/fjvbn2003/duet-lab/wiki/Operations-KO) | [Monitor and assess readiness](https://github.com/fjvbn2003/duet-lab/wiki/Operations) |
| [우리 팀에서 도입 시험하기](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO) | [Run a pilot with your team](https://github.com/fjvbn2003/duet-lab/wiki/Pilot) |
| [실패한 단계부터 확인하기](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting-KO) | [Troubleshoot a failed step](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting) |
| [첫 기여와 브랜치 전략](https://github.com/fjvbn2003/duet-lab/wiki/Contributing-KO) | [Make a first contribution](https://github.com/fjvbn2003/duet-lab/wiki/Contributing) |

> **서비스 노드는 두 대입니다.** 기존 쓰기 경로의 차단과 데이터 대조가 끝날 때까지 승격을 보류합니다. 운영자가 직접 복구를 승인합니다.
>
> **Two service nodes.** Keep B in its current role until an operator verifies that A cannot write, reconciles receipts and approves recovery.

[브라우저에서 12개 실습 보기](https://fjvbn2003.github.io/duet-lab/tools.html?lang=ko) · [Evidence behind the examples](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.md) · [Source](https://github.com/fjvbn2003/duet-lab)

[검색·오프라인 저장](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko) · [Search or save the guide](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en)
