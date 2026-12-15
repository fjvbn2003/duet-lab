# 이 요청을 다시 보내면 중복 처리될까요?

[English](attempts.md) · [macOS 원자료](../examples/attempts.json) · [Ubuntu 원자료](../examples/attempts.linux.json) · [도구 12개 비교](compare.ko.md)

**처음 쓴 요청 ID로 처리 결과부터 확인하세요.** 두 번째 요청은 한 번만 보냈습니다. 두 앱 모두 필요한 확인 응답을 받지 못했습니다. 직후에는 A에서만 그 값이 읽혔습니다. 재연결 뒤에는 B에도 있었습니다.

| 엔진과 앱의 완료 조건 | 두 번째 응답 | macOS 소요 시간 | Ubuntu 소요 시간 | 단절 중 A / B | 재연결 뒤 A / B |
| --- | --- | --- | --- | --- | --- |
| Valkey 9.2, SET 성공과 복제본 한 대의 확인 | SET OK, WAIT 0 | 177 ms | 179 ms | 1, 2 / 1 | 1, 2 / 1, 2 |
| ClickHouse 26.8, 두 사본을 요구하는 동기 삽입 | UNKNOWN_STATUS_OF_INSERT (319) | 5,124 ms | 5,112 ms | 1, 2 / 1 | 1, 2 / 1, 2 |

두 응답의 의미는 다릅니다.

- Valkey는 SET을 받았습니다. 같은 연결에서 `WAIT 1 100`을 보냈더니 결과가 0이었습니다. [WAIT 명령](https://valkey.io/commands/wait/)은 확인 응답을 준 복제본 수를 돌려줍니다. 예시 앱은 최소 한 대의 응답을 받아야 사용자에게 성공을 알립니다. SET 성공만 약속하는 앱이라면 이 요청은 성공 기록으로 분류하세요.
- ClickHouse는 `async_insert=0`, `insert_quorum=2`, `insert_quorum_timeout=5000` 조건이었습니다. 삽입에 실패했다는 응답 뒤에도 행이 남을 수 있습니다. [재시도 중복 제거의 적용 범위](https://clickhouse.com/docs/guides/developer/deduplicating-inserts-on-retries)를 읽고 실제 엔진과 설정, 삽입 블록, 보존 구간을 확인하세요.

시험마다 두 노드를 새로 만들었습니다. 양쪽에서 확인한 첫 번째 요청 뒤 복제망을 끊고 두 번째 요청을 딱 한 번 보냈습니다. 응답 직후와 4초 뒤에 양쪽을 읽었습니다. 연결이 회복된 뒤 2초를 기다려 읽고 15초를 더 기다려 한 번 더 읽었습니다. 소요 시간은 컨테이너 안에서 클라이언트를 부르는 비용을 포함합니다. 환경별 요청 한 건의 기록이므로 다른 장애에서 어떤 값이 남을지 예측할 수 없습니다.

## 서버 없이 다시 대조하기

```sh
python3 -m duet_lab.attempts
python3 -m duet_lab.attempts --replay examples/attempts.linux.json
```

재생할 때마다 새 키로 합성 기록을 인증하고 두 사본 및 B 단독 결과를 계산합니다. B에서 `absent`가 나와도 A의 상태는 알 수 없습니다. 양쪽에서 `present`가 나와도 실제 결제·알림·고객 응답 여부는 별도로 확인해야 합니다.

전용 로컬 Docker 호스트에서 `python3 -m duet_lab.attempts --record new.json`으로 두 장애를 재현할 수 있습니다. 새 파일 이름을 지정하세요. [오프라인 묶음](bundle.ko.md)을 사용할 때는 이미지를 먼저 준비하고 `--bundle-dir "$tools" --expect-sha256 "$pin"`을 추가합니다. 지정한 응답을 관측하지 못하면 실험은 실패합니다. 실패 뒤 실제로 읽힌 값을 기록합니다.

## 실제 마감 구간 검토하기

먼저 [내보내기 규칙](reconciliation.ko.md)을 읽으세요. 성공을 확인한 요청과 결과가 불확실한 요청은 별도로 기록합니다. 모든 원본에서 동일한 요청 ID와 같은 방식으로 계산한 본문 해시를 사용하세요. 두 클라이언트 파일에 같은 ID가 있으면 거부합니다. 여러 시도가 한 업무 ID를 공유한다면 업무 이력과 개별 시도 ID의 관계를 먼저 확인하세요.

예시에는 `client.tsv`에 **성공 한 건**, `uncertain.tsv`에 **미확인 한 건**이 있습니다. 새 비공개 디렉터리에서 `LAB`에 검토한 명령의 절대 경로를 지정하고 접근을 제한한 32바이트 키 `window.key`를 준비합니다. 실제 구간의 건수를 사용하세요. 원래 앱 기록을 보존하고 `client.tsv`에는 성공을 확인한 요청만 넣으세요.

```sh
(
  set -euC
  umask 077
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source client --input client.tsv --count 1 --out client.ledger --json > paid.json
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source uncertain --input uncertain.tsv --count 1 --out uncertain.ledger --json > waiting.json
)
```

**응답을 한 번도 확인하지 못했다면** 구간 전체가 담긴 원본에서 성공이 0건이고 미확인 요청이 한 건 이상인지 먼저 확인하세요. 이때만 실제로 내보낸 0바이트 파일을 사용해 첫 명령의 해당 옵션을 `--source no-acks --input client.tsv --count 0`으로 바꿉니다. 출력 파일 이름은 그대로 두고, 미확인 장부와 두 해시를 모두 보관하세요. 미확인 장부가 없으면 성공 0건이라는 기록을 사용할 수 없습니다. 원본이 없거나 일부가 잘렸다면 빈 파일을 대신 쓰지 말고 중단하세요.

구간을 마감할 때 두 `sha256` 값을 독립적으로 보관합니다. 원하면 `--item paid paid.json --item waiting waiting.json`으로 [한 기록에 서명](signed-window.ko.md)합니다. 각각 `--select paid duet-lab --input paid.json`, `--select waiting duet-lab --input waiting.json`으로 검증합니다. 장애 현장에서 얻은 미검증 파일의 해시를 예상값으로 쓰지 마세요.

아래는 단절 중 A에 두 건, B에 한 건이 있었던 사례입니다. 같은 쌍과 구간과 키로 `a.ledger`와 `b.ledger`를 독립적으로 준비합니다. 각 노드의 실제 건수와 `seal --source a` 또는 `seal --source b`를 사용하세요. 검증한 두 기록에서 `CLIENT_SHA256`과 `UNCERTAIN_SHA256`을 설정하고 대조합니다.

```sh
"$LAB" reconcile --pair shop --window batch-9 --key-file window.key \
  --client client.ledger --client-sha256 "$CLIENT_SHA256" \
  --uncertain uncertain.ledger --uncertain-sha256 "$UNCERTAIN_SHA256" \
  --a a.ledger --b b.ledger --json --details review.tsv
```

B만 읽을 수 있다면 `reconcile`을 `inspect-survivor`로 바꾸고 `--a a.ledger`를 뺍니다. 상세 결과는 새 경로에 쓰세요. 두 명령 모두 서비스에 쓰지 않습니다. 결과를 읽기 전에 종료 코드를 확인합니다.

| `uncertain` 분류 | 검사한 사본에서 확인한 사실 |
| --- | --- |
| `present` | 모든 검사 대상에 시도한 본문이 있습니다. |
| `partial` | 두 사본 중 한쪽에만 있습니다. |
| `absent` | 검사한 사본 어디에도 ID가 없습니다. 재시도해도 안전하다는 뜻은 아닙니다. |
| `different` | 하나 이상의 본문이 다릅니다. ID 재사용이나 내용 변경부터 확인합니다. |

`--uncertain`을 사용하면 두 해시가 모두 필요합니다. 확장한 JSON 보고서는 스키마 2입니다. 미확인 요청은 전부 일치해도 예외에 한 번씩 포함합니다. `acknowledged`, `missing`, `changed`, `extra`에는 중복 집계하지 않습니다. 노드의 기록 수에는 모든 행을 포함합니다. `nodes_disagree`는 클라이언트 결과와 별도로 양쪽 사본을 비교합니다. ID는 선택한 비공개 상세 파일에만 출력합니다.

미확인 요청이 있으면 **종료 코드 1**을 유지합니다. 잘못됐거나 변경된 입력은 **2**로 끝나고 새 예외 파일을 발행하지 않습니다. 미확인 장부를 쓰지 않으면 기존 스키마 1과 종료 코드를 유지합니다. 양쪽 이력을 보존하고 트래픽을 막아 둔 상태에서 운영자가 판단하세요. 어느 명령도 재시도하거나 노드를 승격하지 않습니다.

## 성공을 한 건도 확인하지 못한 구간 실습

OpenSSH가 있는 환경에서 `python3 examples/acknowledgements.py --uncertain --signed`를 실행하세요. 임시 검토 키로 성공 0건 기록과 미확인 4건 기록을 함께 서명합니다. 개인키를 지운 뒤 두 해시를 검증하고 양쪽을 대조합니다. 이후 A 장부를 지우고 B만 확인합니다.

`--million`을 더하면 성공 100만 건과 미확인 4만 건을 담은 다른 구간을 검사합니다. 임시 공간 400 MiB를 준비하세요. A와 B를 함께 읽으면 네 분류가 각각 1만 건이어야 합니다. B만 읽으면 2만 건이 있고 2만 건이 없습니다. 나머지 두 분류는 0건입니다. 본문이 다른 사례는 전부 A에만 심었으므로 B만 읽어서는 발견할 수 없습니다.
