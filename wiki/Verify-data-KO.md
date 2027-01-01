[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data)

## 누락·중복·불확실한 요청

연결이 다시 정상이어도 두 노드에 같은 주문이 빠질 수 있습니다. [사본 6개를 검사한 실험](https://github.com/fjvbn2003/duet-lab/blob/main/docs/copies.ko.md)에서 각 사본은 승인한 과거 시점과 일치했지만 이후 쓰기 여섯 건이 없었습니다.

[결제 한 건을 찾아보세요](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=ko). 처음에는 A와 B의 내역만 보입니다. **영수증 겹쳐 보기**를 누르면 `r-003`이 나타납니다. 두 서버에서 같은 건이 빠져도 마지막 열에는 `equal`이 찍힙니다.

반대의 경우도 있습니다. [응답은 없는데 행은 남아 있었습니다](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko&trial=2&step=3).
[첫 번째 실험](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko&trial=1&step=3)에서는 같은 방식으로 앱 기록이 끊겼지만 다음 행이 없었습니다.
두 경우를 구분하려면 응답을 받은 구간 바깥의 요청도 원래 번호로 확인해야 합니다.

### 백업의 결제 내역과 영수증 비교하기

시작과 끝이 정해진 구간에서 승인한 각 요청의 ID와 금액, 통화를 복원한 기록 및 결제사 영수증과 대조합니다. 결제사에는 승인이 있고 복구본에서 누락됐다면 재결제를 보류하고 원래 요청 ID로 확인하세요. 실습에는 가상 영수증을 사용하고 공개 보고서에 고객 정보를 넣지 마세요.

### 서비스에 접속하지 않고 연습하기

`Duet/duet-lab` 또는 Git으로 받은 Lab 루트에서 실행하세요. 첫 명령은 합성 데이터를 대조하고, 두 번째는 저장된 Valkey와 ClickHouse 기록을 읽습니다.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m duet_lab.attempts
```

| 상황 | 먼저 할 일 |
| --- | --- |
| 양쪽에 같은 값이 있지만 요청 목록에는 더 많은 항목이 있음 | 범위를 닫고 같은 ID·내용 해시를 기준으로 앱의 승인 기록과 대조합니다. |
| 삽입 요청이 시간 초과됨 | 결과 미확인으로 분류하고 양쪽과 외부 효과를 확인합니다. 새 ID로 바로 재시도하지 않습니다. |
| 주문만 같고 요청 번호가 달라짐 | 기존 결과 조회와 중복 차단을 먼저 확인합니다. 금액이나 수량이 다르면 별도 검토합니다. |
| A가 사라져 B만 볼 수 있음 | 승인한 시점과 범위로 B만 검사하고 A는 미검사로 남깁니다. |

### 파일 순서만 바꿨는데 주문이 돌아왔습니다

[전표 순서를 바꿔 보세요](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=ko).
마감 때 보이던 43번이 복원한 B에는 없습니다. RC1·RC2에서 `reconcile`에 `--b`를 두 번 주면
마지막 파일만 읽습니다. 현재 소스는 종료 코드 2로 멈춥니다.
[마감본과 복원본을 따로 대조하세요](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reconciliation.ko.md).
`audit-window`가 인수 오류로 멈추면 이전 실행의 지표가 남을 수 있어 [표본 시각](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.ko.md)도 확인합니다.

### 기록을 따라가 보기

[주문과 요청 번호를 모두 바꿔 보기](https://fjvbn2003.github.io/duet-lab/orders.html?case=new_id_new_order&lang=ko)에서 재고가 세 개 더 예약되는 이유를 확인하세요. [주문 SQL](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reservations.ko.md)은 단일 쓰기 예시입니다. 발송, 결제 등 외부 효과에는 별도의 중복 방지와 대조가 필요합니다.

[승인 기록 대조](https://github.com/fjvbn2003/duet-lab/blob/main/docs/reconciliation.ko.md) · [불확실한 요청](https://github.com/fjvbn2003/duet-lab/blob/main/docs/attempts.ko.md) · [서명한 구간](https://github.com/fjvbn2003/duet-lab/blob/main/docs/signed-window.ko.md) · [복제 확인의 한계](https://github.com/fjvbn2003/duet-lab/blob/main/docs/confirmations.ko.md)

---

[장애 시 쓰기 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO) · [관측과 운영 도입 기준](https://github.com/fjvbn2003/duet-lab/wiki/Operations-KO)
