[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

## 장애 시 쓰기 판단

**A가 응답하지 않으면 쓰기를 보류하고 B의 현재 역할을 유지하세요.** 두 노드만으로는 A의 전원 장애와 네트워크 단절을 확실히 구별할 수 없습니다. [네 번의 선택을 직접 연습](https://fjvbn2003.github.io/duet-lab/manual.html?lang=ko)할 수 있습니다.

[A가 꺼진 Valkey 실험](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=ko&step=3)에서 B의 키 수를 성공 응답 수와 비교하세요. [etcd의 학습자 실험](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=ko&step=3)에서는 데이터가 남아 있어도 스스로 리더가 될 수 없는 이유를 살펴보세요.

### 당직자가 확인할 순서

| 확인할 질문 | 필요한 증거 | 불확실한 경우 |
| --- | --- | --- |
| A가 다시 쓸 수 있나요? | 독립된 경로로 기존 쓰기와 자동 재시작을 막은 기록, 이전 자격 증명의 쓰기 거부 | B를 열지 않습니다. DNS나 접속 실패만으로 판단하지 않습니다. |
| 마지막 성공은 어디까지였나요? | 독립 보관한 요청 ID, 내용 해시, B에서 읽은 결과, 미확정 요청 목록 | 두 원본을 보존하고 누락과 중복을 대조합니다. |
| 복구본으로 서비스를 제공할 수 있나요? | 격리 복원 결과, 이전 백업과의 차이, 앱의 잔액·재고 등 업무 규칙 검사 | 손실 규모와 허용 여부를 서비스 책임자가 검토합니다. |
| 누가 쓰기를 다시 열까요? | 운영자 이름, 승인 시각, 허용할 단일 쓰기 경로, 중단 기준 | 승인을 받을 때까지 중단합니다. |

### 전환 뒤에도 확인하세요

기존 연결 풀, 예약 작업, 메시지 소비자, 예전 DNS를 쓰는 클라이언트를 점검하세요. 허용한 한 경로에서만 검증용 쓰기를 받고 다른 경로의 쓰기가 거부되는지 확인합니다. 이전 노드는 격리한 사본으로 먼저 대조하세요. 차이가 있으면 양쪽 원본을 보존합니다.

[엔진별 절차와 판단 기록](https://github.com/fjvbn2003/duet-lab/blob/main/docs/manual.ko.md) · [강제 중단 사례](https://github.com/fjvbn2003/duet-lab/blob/main/docs/isolated-writer.ko.md) · [B만 남은 경우](https://github.com/fjvbn2003/duet-lab/blob/main/docs/standby.ko.md)

**교대 기록 예시** — 실제 기록은 접근이 제한된 곳에 보관하고 공개 이슈에는 합성 데이터만 사용하세요.

```text
사건 ID / UTC 시각 / 현재 역할
마지막 확인 요청 / 누락 / 중복 / 결과 미확인
A 쓰기 차단 근거 / B의 복원 지점 / 독립 대조 결과
승인자 / 결정 및 이유 / 재중단 조건 / 다음 검토 시각
```

---

[두 서버에서 SQLite 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO) · [누락·중복·불확실한 요청](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO)
