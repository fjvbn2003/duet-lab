# 성공 응답을 받은 요청이 전부 남았을까?

[English](reconciliation.md) · [실행 예제](../examples/acknowledgements.py) · [Duet Lab](../README.ko.md)

[결제 r-003은 어디에 있을까?](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=ko) 두 서버의 거래 내역 위에 고객 영수증을 겹쳐 보세요.

![고객은 r-003 영수증을 받았지만 서버 A와 B에 모두 기록이 없습니다. 두 빈칸을 비교한 결과는 equal입니다.](receipts.ko.svg)

같은 백업으로 두 노드를 복원하면 백업 이후 승인된 결제가 양쪽 모두에서 사라질
수 있습니다. 처리가 끝난 한 구간을 정하고 **클라이언트의 성공 응답 기록과
A, B의 실제 데이터**를 대조하세요. 이 명령은 파이썬 표준 라이브러리만 사용합니다.
서버에 접속하거나, 데이터를 고치거나, 노드를 승격하지 않습니다.

```sh
python3 examples/acknowledgements.py
```

임시 디렉터리에 합성 데이터를 만들고, 차이가 있는 사례와 전부 일치하는 사례를
차례로 실행합니다. 아래는 첫 번째 사례의 예외 목록입니다.

| 요청 ID | 클라이언트 | A | B | A와 B 비교 |
| --- | --- | --- | --- | --- |
| r-003 | ack | missing | missing | equal |
| r-004 | ack | match | changed | different |
| r-005 | unknown | extra | absent | different |

`r-003`은 두 노드에 모두 없습니다. `r-004`는 B의 내용이 다릅니다. `r-005`는
A에만 있고 성공 응답 기록이 없습니다. 처리 직후 응답이 끊겼을 수 있으므로
**다시 요청하거나 지우기 전에 처리 결과부터 확인하세요.**

`python3 examples/acknowledgements.py --million`으로 100만 건 중 B에서 누락된
100건과 A에서 내용이 바뀐 20건을 찾아보세요. 임시 공간 약 400 MiB가 필요합니다.
대조 과정에서는 각 파일에서 한 행씩 읽습니다. 디스크 사용량은 내보낸 데이터와
예외 목록의 크기에 따라 달라집니다.

앱이 요구한 확인을 받지 못했다면 [미확인 장부](attempts.ko.md)에 따로 남기세요.
`--uncertain`에는 두 장부의 독립된 해시가 필요합니다. 양쪽에서 같은 값이 읽혀도
실제 처리 결과는 따로 확인해야 합니다.

## 입력 파일 세 개 준비하기

1. 기존 쓰기 노드를 별도로 격리하고 모든 쓰기 경로를 중단합니다. 두 노드의
   원본, 시점별 백업, 별도로 보관한 클라이언트 기록을 보존합니다. 클라이언트
   파일에는 성공 응답을 받은 요청만 넣습니다. 시간 초과 등 결과를 판단할 수 없는
   요청은 따로 추적합니다.
2. `orders`와 `close-042`처럼 노드 쌍과 처리 구간에 고유한 이름을 붙입니다.
   시각보다 업무 배치 번호나 체크포인트를 기준으로 삼으세요. 각 원본에서 같은
   구간을 일관된 스냅샷으로 읽고 그 스냅샷의 건수도 독립적으로 구합니다. 이미
   잘린 파일의 행 수를 사용하면 누락을 놓칩니다. 한쪽에 접근할 수 없으면
   세 자료 대조를 중단하고 [남은 노드만 확인](#남은-노드만-확인)하세요.
   신뢰할 수 있는 클라이언트 기록이 없으면 어느 쪽도 대조할 수 없습니다.
3. 불변 요청 ID를 사용하고, 세 곳에서 **동일한 규칙으로 직렬화한 본문**의
   SHA-256을 구합니다. 예를 들어 업무 처리와 같은 트랜잭션에 이벤트 한 행을
   기록하고, 내보낼 때 저장된 본문에서 해시를 다시 계산하세요. 스키마 버전,
   인코딩, 널 값, 숫자 정밀도와 필드 순서를 통일하세요. 현재 잔액이나 변경
   가능한 키의 최신 값만으로는 개별 요청을 검증할 수 없습니다.

각 TSV에는 머리글이 없습니다. 한 행은 식별자, 탭 하나, 소문자 16진수 해시
64자리, LF 순서입니다. ID를 바이트 오름차순(`LC_ALL=C`)으로 정렬합니다.
중복 ID, CRLF, 빈 줄, 마지막 LF 누락은 거부합니다. ID는
`[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`에 맞아야 합니다. 노드 쌍과 구간 이름은 같은
문자 집합으로 최대 64바이트입니다. 이름과 ID에 개인정보를 담지 마세요.
`client`에는 성공 기록이 한 건 이상 필요합니다. A와 B는 0건도 허용합니다.
[성공 0건을 별도로 확인한 경우](attempts.ko.md)에만 `no-acks`와 미확인 장부를 함께 사용하세요.

## 신뢰할 수 있는 관리 호스트에서 인증하고 대조하기

저장소 루트에서 시작해 `/path/to/private-export`를 세 파일이 있는 전용 비공개
디렉터리로 바꾸세요. 사고마다 고유한 무작위 32바이트 키를 만들고 별도로
보호하세요. 키는 본인 소유의 일반 파일로 권한이 `0600` 또는 `0400`이어야 합니다.
아래 숫자는 위 예제에서 각 원본을 독립적으로 조회해 얻은 건수입니다.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  cd /path/to/private-export
  python3 -c 'import os; open("window.key", "xb").write(os.urandom(32))'
  duet_seal_export() {
    "$lab" seal --pair orders --window close-042 --key-file window.key \
      --source "$1" --count "$2" --input "$1.tsv" --out "$1.ledger"
  }
  duet_seal_export client 4
  duet_seal_export a 4
  duet_seal_export b 3
  "$lab" reconcile --pair orders --window close-042 --key-file window.key \
    --client client.ledger --a a.ledger --b b.ledger --json --details exceptions.tsv
)
```

JSON 요약에는 건수와 일치 여부, 쌍과 구간 이름을 담습니다. `--details`를 주면
ID가 포함된 예외 TSV를 기록합니다. 본문과 해시는 담지 않습니다. 새 파일의
권한은 `0600`이며 기존 파일을 덮어쓰지 않습니다.

| 종료 코드 | 뜻 | 운영자가 할 일 |
| --- | --- | --- |
| 0 | 세 자료가 해당 구간에서 일치 | 범위, 결과 미상 요청, 복원 상태와 격리를 검토한 뒤 서비스 재개 승인 |
| 1 | 누락, 내용 변경 또는 성공 응답 기록에 없는 요청 발견 | 쓰기 중단 유지, ID별 조사, 승인된 복구 후 새 구간으로 재검증 |
| 2 | 입력, 인증 또는 파일 처리 오류 | 해당 실행 결과를 폐기하고 신뢰할 수 있는 원본에서 다시 추출 |

`exceptions`는 차이가 있는 ID를 한 번씩 셉니다. `nodes_disagree`는 A와 B의
존재 여부나 값이 다른 ID 수입니다. 두 값은 다를 수 있습니다. 이전 실행에서
생성된 파일이 남아 있을 수 있으므로 종료 코드부터 확인하세요.

### B의 장부가 두 개라면 어느 쪽을 읽었을까요?

[전표 두 장의 순서를 바꿔 보세요](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=ko).
RC1·RC2를 고르고 **순서 바꾸기**를 누르면 종료 코드가 0에서 1로 바뀝니다.
**한 파일씩 대조**를 눌러 어느 쪽에 43번이 남았는지 확인하세요.

마감 때 B에는 주문 42번과 43번이 있었습니다. 복원한 B에는 42번만 남았습니다.
앱과 A에는 두 주문이 모두 있습니다. 두 파일의 구간 이름은 같습니다.

| `reconcile`에 넘긴 순서 | RC1·RC2 | 현재 소스 |
| --- | --- | --- |
| `--b b.at-close` | 0 · 일치 | 0 · 일치 |
| `--b b.after` | 1 · 43번 누락 | 1 · 43번 누락 |
| `--b b.after --b b.at-close` | 0 · 일치 | 2 · 검사 중단 |
| `--b b.at-close --b b.after` | 1 · 43번 누락 | 2 · 검사 중단 |

위 표의 ‘현재 소스’ 열을 재현하려면 Lab 루트에서 다음 명령을 실행하세요.
[예제](../examples/order_43.py)가 임시 디렉터리에 SQLite 백업을 두 개 만들고
각각 복원합니다. 두 사본 모두 `integrity_check`를 통과합니다.
[실행 기록](../examples/order-43.json)은 2027년 1월 1일 `0dbd058`까지의 설치용 ZIP 54개와
소스 ZIP 3개에서 네 가지 인수 조합을 대조한 결과입니다.

```sh
python3 -B examples/order_43.py
```

RC1·RC2는 마지막 `--b`만 읽습니다. 세 번째 줄에서 주문 43번이 돌아온 것처럼 보이는 이유입니다.
**인수인계할 때 검사한 파일 이름과 수집 시각을 남기세요.** 두 시점을 비교하려면
B의 파일을 하나씩 지정해 두 번 실행하고 `--details`에도 서로 다른 새 경로를 쓰세요.

지금은 같은 파일을 두 번 지정해도 종료 코드 2로 멈춥니다. 실행 스크립트와 공통 설정에서
같은 옵션을 붙였는지 확인하세요. 이전 실행의 결과 파일이 그대로 남을 수 있습니다.
[수집 지표까지 확인하는 방법](../monitoring/window.ko.md) · [두 사본을 대조한 시험](../tests/test_ledger.py)

## 남은 노드만 확인

[서명 예시](signed-window.ko.md)에 따라 요청 기록의 해시를 검토자와 구간에 연결할
수 있습니다. `checkpoint verify --select paid duet-lab --input receipt.json`으로
얻는 값은 인증한 전체 장부의 해시입니다. JSON 파일 자체의 해시는 별개입니다.

A에 접속할 수 없고 B만 남았다면 앱 쓰기를 계속 닫아 두세요. A 대신 빈 파일을
만들지 마세요. 인증된 빈 파일은 실제로 조회해 결과가 0건이었다는 뜻입니다.

1. 클라이언트 기록의 구간이 닫힐 때 `seal --json`으로 인증하세요. `sha256`은
   인증 태그까지 포함한 **인증 파일 전체**의 해시입니다. 해시와 노드 쌍, 구간,
   건수를 따로 보관하고 키는 비공개로 관리하세요.
2. 복구 시 보관한 기록의 구간과 대상이 맞는지 확인하세요. 검토할 파일을
   그 자리에서 해시한 값으로 대체하면 이전 정상 파일을 구별할 수 없습니다.
3. 같은 구간의 B 기록을 내보내 같은 키로 인증하고, B만 선택해 대조하세요.
   결과를 모르는 요청은 재시도 전에 실제로 처리됐는지 확인하세요.

각 명령을 저장소 루트에서 실행하세요. `/path/to/private-export`를 이번 구간의
전용 비공개 디렉터리로 바꾸세요. 첫 명령은 장애 전 기록 구간을 닫을 때 실행합니다.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  cd /path/to/private-export
  python3 -c 'import os; open("window-043.key", "xb").write(os.urandom(32))'
  "$lab" seal --pair orders --window close-043 --key-file window-043.key \
    --source client --count 4 --input client.tsv --out receipts-043.ledger --json
)
```

복구 시 별도로 보관한 `sha256`을 `CLIENT_SHA256`에 넣고 쌍과 구간을 확인하세요.
A가 남았다면 `--source a`와 `--a`, A의 파일 경로와 A에서 조회한 건수를 사용하세요.

```sh
lab="$PWD/duet-lab"
(
  set -eu
  umask 077
  if [ -z "${CLIENT_SHA256:-}" ]; then
    echo 'CLIENT_SHA256 required' >&2
    exit 2
  fi
  cd /path/to/private-export
  "$lab" seal --pair orders --window close-043 --key-file window-043.key \
    --source b --count 3 --input b.tsv --out b-043.ledger >/dev/null
  "$lab" inspect-survivor --pair orders --window close-043 --key-file window-043.key \
    --client receipts-043.ledger --client-sha256 "$CLIENT_SHA256" \
    --b b-043.ledger --json --details exceptions-043.tsv
)
```

결과에는 `scope=single_node`, `node=b`, `unobserved=a`, `matches_client`가
포함됩니다. 세 자료 대조용 `matched`와 `nodes_disagree`는 출력하지 않습니다.
종료 코드 0은 확인한 사본이 해당 구간의 클라이언트 기록과 일치한다는 뜻입니다.
1은 누락·변경·추가가 있는 경우입니다. 2는 검증 자체가 실패한 경우로, 새 예외
파일을 남기지 않습니다. 결과를 읽기 전에 종료 코드를 확인하세요.

**일치해도 승격이 승인되지는 않습니다.** A의 상태, 구간 밖의 요청, 응답을 받지
못한 요청, B에서 내보낸 파일의 최신성이나 A의 쓰기 차단 여부는 확인하지 못합니다.
기존 서버의 격리를 따로 확인하세요. 두 사본을 확보하면 `reconcile`에 같은
`--client-sha256`을 주어 대조하세요. 이 명령은 여전히 A와 B를 모두 요구하며
기존처럼 해시 옵션 없이도 동작합니다.

`python3 examples/acknowledgements.py --million`은 임시 디렉터리에서
100만 건을 대조한 뒤 시험용 A 파일만 지우고 B를 다시 확인합니다.
단독 검사에서는 B의 누락 100건을, 전체 검사에서는 A의 변경 20건도 찾습니다.

## 인증 범위

첫 줄은 `DUET1<TAB>pair<TAB>window<TAB>source<TAB>count<LF>`입니다.
`source`에는 `client`, `a`, `b` 중 하나가 들어갑니다. 마지막 줄은
`HMAC-SHA256<TAB>소문자 16진수 64자리<LF>` 형식입니다. [Python hmac](https://docs.python.org/3/library/hmac.html)으로
첫 줄과 모든 레코드의 바이트를 [공유 키로 인증](https://www.rfc-editor.org/rfc/rfc2104)합니다.

키를 가진 사람은 새 기록도 인증할 수 있습니다. 최신성, 작성자, 원본 기록의
완전성, 추출 과정의 신뢰성은 보장되지 않습니다. 구간 이름을 재사용하지 말고
인증하기 전에 독립적인 체크포인트와 건수를 확인하세요. 값의 후보가 적으면
해시로도 내용을 추측할 수 있으므로 전송·보관 중 파일을 보호하세요.
일치 결과만으로 자동 승격, 재처리, 트래픽 재개를 허용하지 마세요.
