[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Operations)

## 관측과 운영 도입 기준

### A가 정상인데 앱 연결이 끊깁니다

[주문 2번을 저장한 A가 돌아오는 장면](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4)을 보세요. `HELD · A`는 새 연결을 받지 않는다는 뜻입니다. A가 요청을 받을 수 있다는 상태 응답과 운영자가 프록시를 열었다는 기록은 서로 다릅니다.

1. 프록시가 마지막으로 연결했던 서버와 현재 앱 계정의 권한을 대조합니다.
2. 직접 연결한 세션까지 멈췄는지 확인합니다. 응답을 받지 못한 주문은 양쪽에서 번호로 찾습니다.
3. 확인이 끝날 때까지 연결을 닫아 둡니다. 다른 서버로 바꿀 때는 이전 프록시가 완전히 종료됐는지도 확인합니다.

[실습 방법과 한계](https://github.com/fjvbn2003/duet-lab/blob/main/examples/approved_route/README.ko.md)에서 두 서버를 직접 시험할 수 있습니다. 이 예제는 RC2 배포 뒤에 추가했습니다.

### 권한을 회수한 뒤에도 주문이 늘었습니다

같은 연결에서 이미 끝낸 `INSERT`는 나중에 커밋될 수 있습니다.
[2번 주문을 입력해 둔 실험](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#drain-ko)에서 세 번째와 네 번째 줄을 비교하세요.
앱이 다시 접속해도 권한 검사는 통과했습니다. 새 연결을 막고
[남은 세션과 준비된 거래](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)를 확인하세요. 점검에 통과해도 쓰기 경로는 운영자가 다시 검토합니다.

### 앱 연결이 없는데 검사에서 멈췄습니다

`a_prepared_transactions`가 보이면 A에서 결정을 기다리는 거래를 확인하세요.
[같은 주문을 확정한 경우와 취소한 경우](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko)에서
앱 연결은 모두 0개였습니다. 마지막에는 둘 다 검사를 통과했지만 한쪽 실험에만 2번 주문이 남았습니다.
거래를 임의로 끝내지 마세요. 트랜잭션 관리자의 결정과 앱의 응답을 확인할 때까지 쓰기 전환을 보류합니다.

### pgduet 검사에 통과했는데 마지막 주문 값이 다릅니다

[52번과 53번을 번갈아 보세요](https://fjvbn2003.github.io/duet-lab/cases/ko/pgduet.html#two-clocks).
두 주문 모두 A의 성공 응답을 받은 뒤 B에 썼습니다. 복제를 다시 켜자 두 노드 모두 52번은 A의 값, 53번은 B의 값을 읽었습니다.
`verify`가 0으로 끝나도 두 번째 쓰기가 남았다는 뜻은 아닙니다.

쓰기를 양쪽에서 멈추세요. `pgduet.conflict_log`에서 같은 표와 기본 키를 찾습니다.
`kept_local`은 이 노드의 행을 유지했다는 뜻이고 `applied_remote`는 상대 노드의 행을 받았다는 뜻입니다.
`lost_row`와 앱이 응답한 요청을 대조하세요. 원문에 고객 정보가 포함될 수 있으니 공개 이슈에 붙이지 마세요.
충돌 기록이 없거나 요청을 확인할 수 없다면 운영자가 확인할 때까지 쓰기를 닫아 둡니다.

### 주문 43번은 양쪽에 있는데 영수증은 B에만 있습니다

[같은 데이터에 세 가지 검사 적용하기](https://fjvbn2003.github.io/duet-lab/cases/ko/pgduet.html#missing-receipt)

`pgduet init --all --assume-synced`는 성공했습니다. 주문 테이블은 복제 목록에
들어갔지만 B에만 있는 영수증 테이블은 빠졌습니다. 아래 결과는
[시험한 버전](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f)의 기록입니다.

| 검사 | 종료 코드 | 화면에서 찾을 문구 |
| --- | --- | --- |
| `pgduet verify` | 0 | `NOTE` 행에 `public.receipts`가 있습니다. |
| `pgduet verify --all-managed` | 2 | 같은 테이블이 `FAIL`로 표시됩니다. |
| `pgduet verify --all-managed --require-table public.orders --require-table public.receipts` | 1 | 필수 테이블이 양쪽 관리 목록에 없습니다. |

세 명령 모두 `--wait`를 쓰지 않았습니다. 이 옵션을 붙이면 하트비트를 씁니다.
종료 코드 1은 다른 오류에도 쓰이니 메시지를 읽으세요. 업무에 필요한 목록을
별도로 보관하세요. 양쪽에서 모두 빠진 테이블은 목록끼리 비교해도 찾기 어렵습니다.

누락이 있으면 쓰기 전환을 보류하세요. 두 사본을 보관하고 업무 원장과
대조한 뒤 복구 방법을 정하세요. `add-table`은 기존 행을 복사하지 않습니다.

### 양쪽에 같은 번호가 두 건씩 있습니다

처음부터 두 사본이 다를 수도 있습니다. [pgduet 2c71666](https://github.com/fjvbn2003/pgduet/tree/2c7166684c6856bb67e7af6fdb4bd83077d3b25f)은
41번과 43번이 양쪽에 있으면 43번의 값이 달라도 `init --assume-synced`로 복제를 시작했습니다.
이 옵션은 기존 행을 복사하지 않습니다. 데이터를 미리 넣었다면 쓰기를 막은 상태에서 두 사본을 보존하고,
[표 목록과 실제 주문 내용](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#pgduet-pair)을 먼저 대조합니다.

### 앱 기록이 168번에서 끊겼습니다

[두 서버에서 169번 찾기](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko). A에 쓴 뒤 앱이 답을 기록하기까지는 틈이 있습니다.
두 번째 실험에서 A를 다시 켜 보니 두 서버에 이미 169번이 있었습니다.

자동 재시도를 멈추고 앱에서 원래 요청 번호를 찾으세요. 실험처럼 번호가 연속이라고 가정하면 다른 요청을 조회할 수 있습니다.
두 서버의 행, 앱의 처리 결과, 결제라면 결제사의 승인 내역까지 확인하세요. 한쪽이 안 보이거나 기록이 다르면 쓰기 전환을 멈추고 두 사본을 보관하세요.

### MariaDB 두 대에 대기 1건씩이 찍혔습니다

[주문 2번을 한 번 보낸 시험](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)에서는 두 서버의 거래 식별자가 같았습니다.
건수만으로 같은 거래인지 알 수 없습니다. 앱의 쓰기를 계속 막고
[양쪽에서 `--check-xa`로 확인하세요](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.ko.md). 결과가 없으면 0건으로 간주하지 마세요.
승인 전에 거래 관리자 기록, 실제 주문, 앱이 보낸 응답을 대조합니다.

### A가 OK라고 했는데 B에 주문이 없습니다

[Valkey에서 208번과 209번 비교하기](https://fjvbn2003.github.io/duet-lab/cases/ko/valkeyduet.html#replica-window). A에서 B로 가는 연결을 끊었습니다. B에는 두 건 다 없었습니다. A의 파일 사본을 열어 보니 208번만 남았습니다.

같은 연결에서 `SET` 직후에 `WAIT 1 100`을 실행한 별도 시험에서는 0이 돌아왔습니다. B의 수신을 확인하지 못했다는 뜻입니다. A에는 쓰기가 남았습니다.

요청 ID로 양쪽 기록과 주문 원장을 대조하세요. A의 기록을 확인할 수 없으면 미확인으로 남깁니다. 주문을 자동으로 다시 보내거나 B를 승격하지 마세요. [24회 기록 읽기](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#replica-window)

### 두 저장소 모두 28바이트인데 정산을 시작해도 될까요?

[청구서 43번의 매장 번호와 마감 파일을 확인하세요](https://fjvbn2003.github.io/duet-lab/cases/ko/s3duet.html#saved-invoice). 양쪽이 똑같이 틀리거나 빈 마감 파일을 함께 잃어도 `verify`는 통과했습니다.

마감 때 검토한 `standby_sha256`을 따로 보관하고 B만 읽는 `audit`으로 비교하세요. 일치하지 않으면 쓰기를 보류하고 마감 대장과 대조합니다. [다섯 단계와 누락 응답을 구분하는 법](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#saved-invoice)

### Git 검사에 통과했는데 처음 승인한 금액이 없습니다

[주문 43번의 이전 태그 찾기](https://fjvbn2003.github.io/duet-lab/cases/ko/gitduet.html#saved-refs). 처음 검토한 금액은 700이었고 현재 금액은 900입니다. `gitduet audit`은 두 번 다 통과했습니다. 이전 태그의 주석은 별도 보관본을 넣은 뒤에야 읽혔습니다.

교체 전 계획에 적힌 전체 객체 ID와 보관한 이름을 먼저 대조하세요. 빈 저장소에서 태그가 가리키는 커밋과 주석도 확인합니다. 이 실습은 RC2와 Lab 묶음보다 나중에 나온 [개별 버전 18b6ed22](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#saved-refs)를 씁니다.

### etcd 경보가 꺼지고 두 명령이 0으로 끝났습니다

[주문 42번 다음에 일어난 일](https://fjvbn2003.github.io/duet-lab/cases/ko/etcdduet.html#etcd-space)을 따라가 보세요. RC2의 `etcdduet`과 etcd 3.7.4로 한 시험입니다.

1. `check`는 읽기만 했습니다. 지연은 0이었고 두 사본에서 주문 42번이 보였습니다. B의 파일은 한도를 912 KiB 넘긴 채였습니다.
2. `status`가 확인용 값을 썼습니다. 값은 B에 도착했고 종료 코드는 0이었습니다. B에서 `NOSPACE` 경보가 다시 울렸습니다.
3. 다음 `check`는 `endpoint_error`를 보고했습니다. A는 43·44·45번을 모두 거부했습니다.

쓰기 재개를 보류하세요. 양쪽의 파일 크기와 한도를 먼저 대조하세요. 사용 중인 바이트만 보면 파일 안의 빈 공간을 놓칩니다.
[실험 조건과 측정값](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#etcd-space)에는 경보가 다시 켜진 순서를 남겼습니다.

[별도 VM 두 대에서 다시 시험했을 때](https://github.com/fjvbn2003/duet-lab/blob/main/docs/validation.ko.md#etcd-space-vms)는 B의 파일이 한도를 228 KiB 넘었습니다. 이때도 다음 주문 세 건이 거부됐습니다.

### B에서 공간을 비웠는데도 파일을 쓸 수 없습니다

SeaweedFS 3.85에 150 MiB짜리 임시 디스크를 붙여 가득 채웠습니다. 시험 파일을 지우고 60초 뒤 남은 공간은 1,172 KiB였습니다. 서버를 다시 시작하고 60초를 더 기다려도 A는 200, B는 `503 no: writes_failed`였습니다. 이 시간은 그 시험에서 관찰한 값입니다.

B로 요청을 보내지 말고 여유 공간이 다시 줄어드는지, 메타데이터 쓰기 오류가 있는지 확인하세요. B에만 남은 파일부터 별도 보관한 뒤 두 서버를 처음 쓴 파일 목록과 대조하세요. 실험에서는 비어 있는 디스크로 다시 시작했지만 운영 디스크를 지우면 B에만 있던 파일을 잃습니다.

[파일러 점검 절차](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.ko.md) · [격리 시험의 fill_disk 함수](https://github.com/fjvbn2003/weedduet/blob/main/test/routing.sh)

### 어떤 신호가 빠졌나요?

[수집기](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/README.md)는 설치한 도구의 읽기 전용 `check --json` 결과를 Prometheus용 파일에 기록합니다. [알림 규칙 11개](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.yml)와 [규칙 시험](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.test.yml)을 함께 검토하세요. 알림은 운영자를 호출하는 용도로 사용합니다. 자동 승격, 재시작, DNS 변경을 연결하지 마세요.

| 신호 | 다음 확인 |
| --- | --- |
| `DuetReplicationDegraded` | 양쪽 역할, 복제 위치와 실제 요청을 대조합니다. |
| `DuetCollectorFailed` | 계정, 실행 파일, 타임아웃과 권한을 점검합니다. 수집 실패만으로 데이터 손실을 추정하지 마세요. |
| `DuetSampleIncomplete` | 각 노드의 수집 시각, 수집 성공 여부, 상태 지표를 따로 봅니다. 빠진 값을 0으로 바꾸지 마세요. |
| `DuetSampleStale`, `DuetSampleMissing`, `DuetClockSkew` | 수집 주기와 시간 동기화, 노드 목록과 exporter 접근을 확인합니다. |
| `DuetWindowExceptions` | 승인한 거래 구간의 누락·변경·결과 미확인 요청을 따로 검토합니다. |

[승인한 구간 검사](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.ko.md) · [SeaweedFS 파일 전수 검사](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/tree.ko.md)

### 두 노드가 응답해도 지표가 빠질 수 있습니다

A와 B의 `up`은 모두 1이었습니다. A에는 `duet_healthy`가 없었고 B에는 `duet_collector_success`가 없었습니다. 이때 B의 상태 0만 보고 복제 이상을 단정할 수 없습니다. 두 지표를 다시 수집하니 A는 정상이고 B에서만 이상이 확인됐습니다.

두 모의 대상을 쓴 [Prometheus 시험 기록과 조회식](https://github.com/fjvbn2003/duet-lab/blob/main/docs/metric-gap.ko.md) · [두 경보를 대조한 그림](https://fjvbn2003.github.io/duet-lab/metric-gap.ko.svg). `DuetSampleIncomplete`는 RC2 공개 뒤에 추가했습니다.

### 예외가 0.5건이라면

대시보드가 두 값을 평균 냈는지 확인하세요. 원본도 0.5라면 주문이 몇 건 빠졌는지 알 수 없습니다.
[같은 응답을 읽은 두 규칙](https://fjvbn2003.github.io/duet-lab/window-metrics.ko.svg)에서
이전 규칙은 바로 예외를 알렸습니다. 바꾼 규칙은 2분 뒤 `DuetWindowAuditIncomplete`를 보냈습니다.
[원본 조회와 알림 경로 확인](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.ko.md#예외가-05건으로-찍혔습니다)

### 두 서버가 모두 주 서버로 보입니다

Valkey의 `local_primary`는 주 서버에서 1, 복제본에서 0입니다. 대시(–)는 값이 없다는 뜻입니다. A와 B를 각각 한 번씩 읽던 수집 대상 a와 b에 같은 응답을 넣어 봤습니다.

[![A의 역할은 1, B는 0이었다. 수집 대상 a와 b가 모두 A의 응답을 받아 두 곳에 1이 기록됐다.](https://fjvbn2003.github.io/duet-lab/role-flags.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pair-roles-KO)

앞의 다섯 장면에서 A와 B는 계속 작동했습니다. 마지막에만 A의 Valkey를 멈췄습니다. 두 서버의 수집기는 계속 응답했지만 역할 값은 둘 다 사라졌습니다. 원래 A를 다시 켠 뒤 두 서버에서 43번 주문의 값이 같은지 확인했습니다.

쓰기 전환을 보류하고 수집 주소부터 확인하세요. 두 서버에 따로 접속해 역할과 마지막 요청을 대조합니다. [수집 실험과 선택 경보 세 가지](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/roles.ko.md)는 RC2 배포 뒤에 추가했습니다.

### 불일치가 해제됐습니다. B는 돌아왔을까요?

16시 42분 23초(UTC)에 Alertmanager에서 불일치가 해제됐다는 알림이 왔습니다. 수집 주소 두 곳은 여전히 응답했지만 B의 값이 사라져 A와 비교할 수 없었습니다.

[![불일치 해제와 확인 불가 알림 사이 118.8초 동안 두 노드의 검토 요청은 계속 열려 있었다.](https://fjvbn2003.github.io/duet-lab/notice.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Role-notices-KO)

모의 입력을 사용한 이 실험에서 다음 알림은 118.8초 뒤에 왔습니다. 그동안 두 노드의 역할을 확인해 달라는 `DuetPairRoleReview` 요청은 그대로 남았습니다. B의 값이 없을 때와 양쪽 값이 뒤바뀌었을 때 모두 쓰기 전환을 보류하세요.

[알림이 도착한 순서와 선택 규칙](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/notice.ko.md) · [모의 입력과 수신 시각](https://github.com/fjvbn2003/duet-lab/blob/main/examples/role-notices.json) · [두 VM에서 A를 실제로 멈춘 기록](https://github.com/fjvbn2003/duet-lab/blob/main/examples/notice-valkey.json)

### 지표 하나로 판단하기 어려운 세 가지 경우

- [MariaDB의 복제 지연이 사라졌습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/mariaduet.html#ubuntu) 연결을 끊자 지연 시간이 비었고 B에는 이전 값이 남았습니다. 빈칸을 0초로 채우지 마세요.
- [NATS 메시지가 양쪽에 네 건씩 있었습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/natsduet.html#ubuntu) 대기 건수는 0이었지만 네 번째 본문이 달랐습니다. 덮어쓰기 전에 생산자와 소비자의 기록을 확인하세요.
- [SeaweedFS에서 32번 파일을 읽었습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/weedduet.html#rejoin) 그보다 앞선 28번은 빠졌습니다. 처음에 성공 응답을 받은 경로를 하나씩 대조하세요. [파일이 모두 있을 때](https://fjvbn2003.github.io/duet-lab/cases/ko/weedduet.html#one-byte)에도 대조 목록의 출처를 확인하세요.

### node_exporter가 멈추면 경보가 오나요?

감시 대상 목록을 어디에 두었는지에 따라 다릅니다. `DuetSampleMissing`은 수집한 시료를 같은 서버의 목록과 비교합니다. 서버에 접근할 수 없는 상태에서 두 지표가 함께 사라지면 경보도 사라질 수 있습니다.

[두 노드용 선택 예제](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/pair.example.yml)는 Prometheus에도 대상 목록을 둡니다. 수집 실패 후 대상 목록에서 노드가 빠져도 관측 공백은 이어집니다. 규칙이 처음 공백을 감지한 시점부터 `DuetObservationGap`의 2분 대기가 시작됩니다. 대상 탐색이나 알림 발송에도 시간이 걸립니다. 경보가 늦었다면 `prometheus_rule_group_iterations_missed_total`로 규칙 평가가 누락됐는지 확인하세요.

1. 해당 작업과 인스턴스의 `up`을 확인하세요. 0이면 수집 실패입니다. 값 자체가 없으면 대상 탐색 설정과 최종 레이블을 확인하세요.
2. `node_textfile_scrape_error`가 1이면 파일을 읽거나 해석하는 중에 오류가 난 것입니다. 서버에 접근할 수 있는데도 값이 없으면 파일 수집 기능이 켜져 있는지 확인하세요.
3. 두 서버 모두 해당 도구와 노드 쌍의 `duet_expected` 값이 1인지 확인합니다. 마지막 수집 시각과 요청별 데이터도 대조해야 합니다.

당직자에게 실제 알림이 도착하는지도 시험하세요. 신호가 빠져 있으면 쓰기 전환을 보류하세요. 경보가 해제돼도 마지막 주문이 복제됐는지는 별도 확인이 필요합니다.

### 폐쇄망으로 서비스 이미지 반입하기

각 사이트의 허용 목록에 이미지 출처, 승인한 플랫폼별 다이제스트, 이미지 설정 ID, 순서대로 나열한 레이어 DiffID를 기록하세요. 신뢰하는 환경에서 [Podman으로 저장](https://docs.podman.io/en/latest/markdown/podman-save.1.html)하고, 반입 파일의 해시를 독립된 경로로 전달합니다. 수신자는 해시를 확인한 뒤 격리된 빈 저장소에 [불러옵니다](https://docs.podman.io/en/latest/markdown/podman-load.1.html). 형식 변환으로 매니페스트 해시가 바뀔 수 있습니다. 원래의 승인 기록을 유지하고, 설정 ID·OS·아키텍처·[레이어 순서](https://github.com/opencontainers/image-spec/blob/main/config.md#layer-diffid)를 별도로 대조하세요. 일치하지 않으면 실행을 멈춥니다.

### 실제 서비스의 도입 기준

- 허용할 데이터 손실량(RPO)과 복구 시간(RTO)을 업무 단위로 정하고 최대 부하와 실제 디스크 용량에서 복구까지 측정합니다.
- 두 서비스 노드가 같은 장애 원인에 영향을 받는지 확인합니다. 접근 권한, 인증서 교체, 독립된 차단 수단과 재기동 금지를 시험합니다.
- 이전 시점의 백업을 별도 보관하고 승인한 요청 목록과 대조합니다. 전환을 거부해야 하는 경우도 훈련합니다.
- 새 엔진 버전마다 해당 빌드와 설정으로 복제, 중단, 복원, 재시도를 검증한 뒤 변경을 승인합니다. 공개 실험의 결과만으로 무손실이나 SLA를 약속할 수 없습니다.

---

[누락·중복·불확실한 요청](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO) · [우리 팀에서 도입 시험하기](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO)
