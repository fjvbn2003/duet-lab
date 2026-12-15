# 쓰기 노드 장애에 대비해 마감한 구간에 서명하기

[English](signed-window.md) · [앱 요청 내보내기](reconciliation.ko.md) · [수집기](../monitoring/tree.ko.md) · [다른 도구](standby.ko.md)

앱이 성공 응답을 받은 기록과 두 사이트에 있어야 할 디렉터리를 독립된 검토자가 함께 승인할 때 사용합니다. 검토 절차와 키 관리가 필요합니다. 해시를 이미 독립적으로 보호한다면 기존처럼 `--client-sha256`과 `--tree-reference`만 사용할 수도 있습니다.

먼저 아래 예시를 실행해 보세요. 합성 요청과 일회용 OpenSSH 키를 사용합니다. 서명 개인키를 지운 뒤 양쪽과 B 단독 결과를 대조합니다. `--million`을 추가하면 성공 응답 100만 건에 변경 20건과 누락 100건을 심어 확인합니다.

```sh
python3 examples/acknowledgements.py --signed
```

모든 응답을 잃었다면 [성공 0건과 미확인 요청을 함께 검증하는 예제](attempts.ko.md)를 확인하세요. `--uncertain`을 추가해 실행할 수 있습니다.

## 1. 두 기준 준비하기

이후 예시는 신뢰하는 호스트의 새 비공개 디렉터리에서 실행합니다. `LAB`에는 검토한 duet-lab 실행 파일, `WEED_REPO`에는 검토한 weedduet 저장소의 절대 경로를 지정합니다. 접근을 제한한 32바이트 HMAC 키 `window.key`, 성공 응답 12개를 정렬한 `client.tsv`, 서비스와 독립적으로 보관하고 변경을 막은 `/archive/orders` 원본이 필요합니다. 예시는 요청당 한 파일입니다. 실제 서비스의 대응 관계와 수량은 별도로 확인하세요. 먼저 [내보내기 형식](reconciliation.ko.md)을 읽고 명령이 예상과 다르게 끝나면 중지하세요.

```sh
(
  set -euC
  umask 077
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source client --input client.tsv --count 12 --out client.ledger --json > receipt.json
  python3 "$WEED_REPO/examples/review_tree.py" /archive/orders \
    --path /buckets/orders --min-files 12 > orders.json
  "$LAB" checkpoint build --pair shop --window batch-9 \
    --item paid receipt.json --item orders orders.json --out recovery.json
)
```

`checkpoint build`는 입력 형식을 검사합니다. 영수증의 진위를 확인하거나 저장소에 접속하지 않습니다. 별도로 확인한 건수와 장부 전체의 SHA-256, 원본 내용, 디렉터리 경로와 대상을 검토하세요. 트리 파일에는 노드 쌍과 구간이 없으므로 검토자가 대응 관계를 확인해야 합니다. 두 서비스 노드와 분리해 원본을 보호하세요. HMAC 키가 있는 누구나 새 장부를 만들 수 있습니다.

## 2. 별도로 검토하고 서명하기

운영자가 명시적으로 승인한 뒤 검토자가 별도 신뢰 환경에서 기록의 원본 바이트에 서명합니다. 이미 보호 중인 키를 사용하세요. 시험용 키를 쓰거나 자동으로 서명하면 안 됩니다. 바꾸지 않은 기록과 함께 `recovery.json.sig`를 전달하세요.

```sh
ssh-keygen -Y sign -f "$REVIEWER_KEY" \
  -n duet-checkpoint@fjvbn2003.github.io recovery.json
```

## 3. 남은 사본 확인하기

예상한 노드 쌍과 구간은 독립된 경로에서 확인합니다. `SIGNERS`와 `REVOKED`도 기록과 별개로 신뢰하는 OpenSSH 정책에서 가져오세요. 첫 파일은 `reviewer`에 `namespaces="duet-checkpoint@fjvbn2003.github.io"`와 승인한 공개키를 연결합니다. 두 번째는 폐기된 키 목록이나 KRL입니다. [OpenSSH 서명 안내](https://man.openbsd.org/ssh-keygen.1#ALLOWED_SIGNERS)를 참고하세요.

예시는 만든 지 1시간 이내인 기록과 공백까지 같은 원본 JSON을 확인합니다. 검토 절차에 맞게 기한을 정하세요. 기한은 승인 기록을 만든 시각에 적용되며 데이터의 최신성을 보장하지 않습니다. 시계를 동기화하세요. 이번 장애 예시에서 B에 남은 두 건을 `b.tsv`에 내보냅니다. 실제로 읽은 수량만 기록하세요.

```sh
(
  set -eu
  umask 077
  pin=$("$LAB" checkpoint verify recovery.json --pair shop --window batch-9 \
    --identity reviewer --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" \
    --max-age-seconds 3600 --select paid duet-lab --input receipt.json)
  "$LAB" seal --pair shop --window batch-9 --key-file window.key \
    --source b --input b.tsv --count 2 --out b.ledger
  "$LAB" inspect-survivor --pair shop --window batch-9 --key-file window.key \
    --client client.ledger --client-sha256 "$pin" --b b.ledger --details exceptions.tsv --json
)
```

B에 처음 두 값만 정확히 남았다면 종료 코드 1과 누락 10건을 예상합니다. 0은 해당 사본이 일치한다는 뜻이고 2는 검증 실패입니다. `--details`에는 매번 새 경로를 사용하세요. 양쪽을 읽을 수 있게 되면 같은 검증값을 `reconcile`에도 사용합니다.

## 4. 수집기에 개인키를 주지 않고 두 사이트 확인하기

승인한 기준 파일과 기록, 분리 서명을 보호한 디렉터리에 둡니다. 같은 독립 정책을 사용하고 `OUT`은 접근을 제한한 수집 파일 디렉터리로 정하세요. 아래 읽기 전용 검사는 이미 마감해 바뀌지 않는 경로와 신뢰하는 두 Filer 연결을 전제로 합니다. 주소는 각 내부 엔드포인트로 바꾸세요.

```sh
"$LAB" collect --pair shop --window batch-9 --directory "$OUT" --deadline 30 \
  --tree-reference orders.json --tree-checkpoint recovery.json --item-name orders \
  --identity reviewer --allowed-signers "$SIGNERS" --revoked-keys "$REVOKED" \
  --max-record-age-seconds 3600 /usr/local/bin/weedduet \
  --a http://filer-a:8888 --b http://filer-b:8888 --max-age-seconds 10
```

수집기는 두 사이트에 접속하기 전에 운영자 기록을 검증하고 결과를 발행하기 전에 재검증합니다. 서명이 유효해도 데이터가 다를 수 있습니다. `duet_weedduet_tree_reference_signed`와 `duet_weedduet_tree_verified`를 모두 확인하세요. [독립된 감시 목록](../monitoring/tree.ko.md)에서 `check="signed_tree"`를 사용합니다. 신뢰 자료가 없거나 만료되면 복구를 중지합니다. [두 호스트 시험 결과](seaweed.ko.md)를 참고하세요.

두 사본의 장부가 준비되면 [서명한 앱 이력과 대조](../monitoring/window.ko.md)하세요.
이 예에서는 앱 기록이 `paid` 하나이므로 `--uncertain`을 뺍니다. 앱 이력 대조와
`collect`로 검사한 `orders` 디렉터리의 결과를 각각 확인하세요.

**어느 단계도 역할을 바꾸지 않습니다.** 기존 쓰기 노드를 격리하고 누락·응답 불명 건을 조사하고 복구한 앱을 확인한 뒤 운영자가 별도로 결정할 때까지 쓰기를 막아 두세요.
