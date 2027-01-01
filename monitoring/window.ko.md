# 두 사본에서 같은 주문이 사라졌을 때 경보 받기

[English](window.md) · [수집기 설정](README.md) · [경보 규칙](rules.yml) · [운영자 서명](../docs/signed-window.ko.md)

고객은 주문 2의 성공 응답을 받았습니다. 그런데 A와 B에는 주문 1만 있습니다. 두 서버를 비교하면 차이가 0건입니다. 고객에게 성공을 알린 기록과 각각 대조하면 **예외 1건**을 찾을 수 있습니다. 이때는 쓰기를 계속 막아 두고 세 이력을 모두 보존하세요.

저장소 루트에서 Python 3와 `ssh-keygen -Y`를 지원하는 OpenSSH로 실습할 수 있습니다. 가상 거래를 만들고 일회용 서명 키를 지운 뒤, 비공개 예외 목록과 외부에 노출할 집계가 일치하는지 확인합니다. 마지막에는 A 장부를 지우고 B만 검사합니다. 서버를 띄울 필요는 없습니다.

```sh
python3 examples/acknowledgements.py --signed
python3 examples/acknowledgements.py --signed --uncertain
```

| 실습 | 예외 | A와 B의 차이 | 원인 |
| --- | ---: | ---: | --- |
| 첫 번째 서명 구간 | 3 | 2 | 양쪽에서 같은 주문 한 건이 빠졌고 한 건의 내용이 바뀌었으며 출처를 확인해야 하는 ID가 한 건 있습니다. |
| 두 번째 서명 구간 | 0 | 0 | 성공한 네 건이 두 사본과 일치합니다. |
| 응답을 확인하지 못한 구간 | 4 | 2 | 양쪽에 존재, 양쪽에서 누락, 한쪽에만 존재, 내용 불일치가 한 건씩입니다. 모두 검토해야 합니다. |

## 마감한 구간 확인하기

1. 해당 구간의 변경을 막고 원본 이력을 보존합니다. [요청 ID 순서로 내보내고](../docs/reconciliation.ko.md) 각 건수를 독립적으로 확인합니다. 같은 쌍과 구간, 보호된 32바이트 키로 앱과 A, B의 역할을 구별해 장부를 만듭니다. 내보내지 못한 자료를 빈 파일로 대체하지 마세요.
2. 별도 운영자가 [기록을 확인하고 서명](../docs/signed-window.ko.md)합니다. 성공 장부는 `paid`, [미확인 요청](../docs/attempts.ko.md)이 있으면 그 장부도 `waiting`으로 포함합니다. 서명 전에 빠뜨린 요청은 서명만으로 찾을 수 없습니다. 원본과 서명 기록은 두 서비스 노드 밖에 보관하세요.
3. 비공개 작업 디렉터리에서 `LAB`에 검토한 실행 파일 경로를 지정합니다. 신뢰하는 별도 경로에서 받은 `SIGNERS`와 `REVOKED`, 이미 알고 있는 쌍과 구간 이름을 사용합니다. `OUT`은 node_exporter가 읽을 수 있는 기존 전용 디렉터리입니다. 검사용 HMAC 키와 허용된 공개키만 준비하고 서명 개인키는 분리합니다.

아래는 두 앱 장부를 모두 쓰는 예입니다. 장부는 실제로 내보낸 건수로 만들고 `recovery.json.sig`를 `recovery.json`과 같은 곳에 둡니다.

```sh
"$LAB" audit-window --pair shop --window batch-9 --key-file window.key \
  --record recovery.json --identity reviewer \
  --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" --max-age-seconds 3600 \
  --client client.ledger --uncertain uncertain.ledger \
  --a a.ledger --b b.ledger --directory "$OUT" --json
```

서명한 앱 장부가 성공 장부 하나뿐일 때만 `--uncertain uncertain.ledger`를 뺍니다. 항목 이름이 다르면 `--client-item`과 `--uncertain-item`을 지정하세요. 서명된 `duet-lab` 항목을 각각 한 번씩 사용해야 합니다. 승인한 장부 해시와 각 장부의 HMAC을 확인하고 읽기가 끝나면 서명과 키 폐기 여부, 유효기간을 다시 검사합니다. 원본 메타데이터 JSON의 바이트까지 대조하려면 `checkpoint verify --input`으로 확인하세요. 같은 서명에 포함된 디렉터리나 다른 도구의 계획은 별도로 검사합니다.

| 종료 코드 | 운영자가 할 일 |
| --- | --- |
| 0 | 제출한 두 장부가 이 구간의 승인 기록과 일치합니다. 원본의 출처와 시점, 기존 노드 격리, 앱 동작을 별도로 확인하세요. |
| 1 | 쓰기를 막고 같은 검증값으로 비공개 경로에서 [`reconcile --details`](../docs/attempts.ko.md)를 실행합니다. 최초 요청 ID로 실제 처리 결과부터 확인하세요. |
| 2 | 중단하고 두 사본, 구간, 시각, 승인자, 키와 출력 경로를 확인합니다. B만 남았다면 아래 절차를 따르세요. |

**종료 코드 2인데 지표에 성공이 남아 있습니다.** 예를 들어 현재 소스에서 `--window`를
두 번 주면 `audit-window`는 파일을 열기 전에 멈춥니다. 이전 `.prom` 파일과 시각은 그대로입니다.
옵션을 한 번만 주고 서명 기록의 구간과 달라서 검증이 실패하면, 지표를 정상적으로 게시할 수 있는
경우 `duet_collector_success`가 0으로 바뀝니다. 마지막 실행의 종료 코드와 표본 시각을 함께 확인하세요.
[한 구간에서 서로 다른 두 사본을 읽은 예](../docs/reconciliation.ko.md)

## B만 남은 경우

위 명령에서 `--a a.ledger`를 `--survivor b`로 바꾸고 `--directory "$OUT"`을 뺍니다.
`--b b.ledger`와 서명된 앱 장부는 모두 유지하세요. A만 남았을 때는 반대로 지정합니다.
서버가 한 대 없다고 해서 미확인 요청을 제외하면 안 됩니다.

단독 검사는 두 노드의 지표를 발행하지 않습니다. 서명이 유효하고 B의 기록이
일치하면 종료 코드는 0이지만 `comparison.unobserved`에 `a`가 표시됩니다.
A가 격리됐는지, A에 추가 쓰기가 있었는지는 알 수 없습니다. 미확인 요청이 있으면
항상 1입니다. 비공개 상세 목록은 [`inspect-survivor`](../docs/signed-window.ko.md)로
같은 검증값과 장부를 대조해 얻으세요.

## 경보 설정하기

일회성 검사라면 `--directory`를 뺍니다. 감시 중에는 한 쌍당 한 작업만 `duet_window_shop.prom`을 교체하도록 합니다. 파일은 0644로 생성되므로 디렉터리 접근 권한을 제한하세요. 지표에는 쌍과 도구, 노드, 결과 분류, 집계, 시각만 담습니다. 구간 이름이 있는 JSON은 비공개로 보관하세요. 검증이 실패하면 이전 결과를 실패 표본으로 교체합니다. 잘못된 명령 인자, 잠금 충돌, 파일 발행 실패 때는 이전 파일이 남을 수 있습니다.

[규칙을 설치하고 시험](README.md#load-the-rules)한 뒤 같은 수집기가 읽는 **별도** 고정 목록 파일에 다음 줄을 넣으세요.

```text
duet_expected{tool="duet-lab",pair="shop"} 1
```

| 경보 | 확인할 내용 |
| --- | --- |
| `DuetWindowExceptions` | `duet_window_exceptions`와 `duet_window_nodes_disagree`를 비교합니다. 노드별 `missing`, `changed`, `extra`를 확인하세요. `duet_window_uncertain`은 `present`도 검토합니다. |
| `DuetWindowReviewExpired` | 앞서 검증한 기록의 유효기간이 지났습니다. 독립적인 재검토를 요청하세요. |
| `DuetWindowAuditIncomplete` | 수집 성공으로 표시됐지만 예외 건수나 만료 시각이 없거나 유효하지 않습니다. 원본 파일과 라벨을 확인하세요. |
| `DuetCollectorFailed`, `DuetSampleIncomplete`, `DuetSampleMissing`, `DuetSampleStale`, `DuetClockSkew` | 결과를 알 수 없습니다. 종료 코드와 수집기, 시각, 감시 목록, 실행 일정을 확인하세요. 이미 만료된 기록은 다음 검사에서 검증에 실패합니다. |

기본 규칙은 1분마다 평가합니다. 감시 중에는 약 1분마다 검사를 완료하세요. 3분보다 오래된 표본은 별도로 경고합니다. 큰 장부 검사에 시간이 더 필요하면 주기와 테스트를 함께 조정하세요. `up`과 `node_textfile_scrape_error`도 따로 감시합니다. 검토를 마치면 근거를 보관하고 지표 파일과 목록 항목을 함께 정리합니다.

## 예외가 0.5건으로 찍혔습니다

주문 한 건을 대조하면 그 주문은 예외 목록에 한 번 들어가거나 빠집니다.
화면에 `0.5`가 보이면 먼저 **가공 전 값**을 확인하세요. 대시보드에서
두 시점의 값을 평균 냈다면 원본이 정수여도 소수로 보일 수 있습니다.

```promql
{tool="duet-lab",pair="shop",
 __name__=~"duet_sample_timestamp_seconds|duet_collector_success|duet_window_exceptions|duet_window_valid_until_timestamp_seconds"}
```

같은 시각에 같은 대상에서 읽은 네 줄을 대조합니다. `job`, `instance`, `pair`뿐 아니라
`zone` 같은 추가 라벨도 맞아야 합니다. 예외 건수와 만료 시각은 0 이상의 정수입니다.
만료 시각에 적힌 초까지는 유효합니다. 만료 시각이 지났고 건수도 잘못됐다면 두 경보가 함께 뜰 수 있습니다.

![0.5가 세 번 들어왔습니다. 예전 규칙은 즉시 예외를 알렸고, 새 규칙은 2분 뒤 값 오류를 알렸습니다. 새 검사에서 0건이 들어오자 두 경보가 해제됐습니다.](../docs/window-metrics.ko.svg)

[두 Prometheus의 관측 기록](../examples/window-metrics.json)에서 `partial`을 찾아보세요.
18시 35분 24초(UTC)에 두 프로세스가 같은 `0.5`를 읽었습니다.
[이전 규칙](https://github.com/fjvbn2003/duet-lab/blob/0dbd058c6678de1c3097d1298b2adc56c0c70132/monitoring/rules.yml)은
즉시 `DuetWindowExceptions`를 냈고, 새 규칙은 2분 뒤 `DuetWindowAuditIncomplete`를 냈습니다.
두 경보 모두 새로 서명해 대조한 결과를 받은 다음 평가에서 해제됐습니다.

- Prometheus 3.5.0 두 개가 같은 모의 응답 9개를 2초마다 읽었습니다. 정상, B에서 한 건 누락, 서명 파일 누락은 실제 `audit-window`의 출력입니다. 나머지 여섯 응답은 시험용 전송 과정에서 값을 바꾸거나 라벨을 추가했습니다. 외부로 알림을 보내지 않았습니다.
- **교체 전** RC1·RC2의 `DuetWindowAuditIncomplete`는 고정 목록의 라벨을 씁니다. 새 규칙은 수집 성공 지표의 라벨을 씁니다. 목록에만 있는 `check`로 당직자를 정한다면 먼저 알림 경로와 무음 설정을 시험하세요.
- 고정 목록이 없어도 최신 성공 표본에서 건수나 만료 시각이 빠지거나 잘못되면 경고합니다. 표본 자체가 사라졌을 때 `DuetSampleMissing`이 동작하려면 `duet_expected`가 필요합니다. 수집기가 통째로 사라지는 경우도 따로 감시하세요.
- 원본 파일과 수집 설정을 확인하고 같은 구간을 다시 검증하세요. 경보를 끄려고 건수를 0으로 덮어쓰거나 만료 시각을 늘리지 마세요.

**유효기간은 서명 대상 기록을 만든 시각이 기준입니다.** 예전 장부를 다시 읽어도 현재 서버의 상태를 알 수 없습니다. 한 쌍에는 한 번에 한 구간만 표시됩니다. 이 결과로 재시도, 승격, 쓰기 재개를 자동 실행하지 마세요.
