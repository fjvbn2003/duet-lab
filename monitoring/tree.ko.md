# SeaweedFS의 두 사본을 원본과 비교하기

[Duet Lab](../README.ko.md) · [English](README.md#verify-a-closed-seaweedfs-directory) · [경보 규칙](rules.yml) · [검증 사례](rules.test.yml)

[쓰기 노드를 중지한 시험](../docs/isolated-writer.ko.md)에서 복제 확인용 파일은 다시 도착했지만 B에는 클라이언트가 성공 응답을 받은 객체 10개가 없었습니다.
평소의 가벼운 연결 검사와 별도로, **쓰기를 마친 버킷이나 경로**를 독립적으로 보관한 원본과 대조하세요.

## 기준 파일을 승인하는 절차

1. 쓰기를 모두 마치고 변경을 금지합니다. 파일이 최소 1개 있어야 합니다.
2. 서비스의 A나 B에서 가져온 사본을 기준으로 삼지 마세요. 변경할 수 없게 보관한 원본으로 아래 명령을 실행합니다. 예시는 검토한 weedduet 저장소에서 실행합니다.

```sh
python3 examples/review_tree.py /archive/orders \
  --path /buckets/orders --min-files 12 > orders.json
```

3. 종료 코드가 0인지, 경로와 파일 수, 바이트 합계, 해시가 예상과 맞는지 확인합니다.
4. 운영자가 승인한 파일을 신뢰할 수 있는 경로로 배포합니다. 수집기와 두 서버에서 파일이나 상위 디렉터리를 변경할 수 없게 합니다. 파일 안의 해시만으로는 승인자를 확인할 수 없습니다.

## 검사와 경보 설정

Duet Lab 저장소에서 실행합니다. `out`은 node_exporter가 읽을 수 있는 전용 디렉터리입니다. 예시의 HTTP 주소는 외부에 노출하지 않고 암호화된 사설망에서만 사용합니다.

```sh
./duet-lab collect --directory "$out" --pair closed --deadline 30 \
  --tree-reference /etc/duet/orders.json /usr/local/bin/weedduet \
  --a http://filer-a:8888 --b http://filer-b:8888 --max-age-seconds 10
```

검사 범위마다 `pair` 이름을 다르게 정합니다. 연결만 확인하는 작업과도 이름을 구분합니다. 같은 exporter의 별도 고정 `.prom` 파일에 다음 줄을 추가합니다.

```text
duet_expected{tool="weedduet",pair="closed",check="tree"} 1
```

수집기는 같은 두 주소에서 `verify --read-data --summary`를 먼저 실행한 후 `check`를 실행합니다. 두 명령에 하나의 제한 시간이 적용됩니다.
실행 파일 뒤에는 `--a`, `--b`, `--max-age-seconds`, 연결 검사에 적용할 `--timeout`만 허용합니다.
양쪽 목록의 바이트 총합이 기준의 두 배를 넘으면 검사를 중단합니다. 전체 읽기 비용에 맞춰 주기와 오래된 표본을 감지하는 경보 시간을 조정하세요.

| 결과 | 확인할 사항 |
| --- | --- |
| `duet_weedduet_tree_verified 0` | `duet_fault` 원인을 확인하고 양쪽 이력을 보존합니다. 두 사본이 같아도 승인한 원본과 다를 수 있습니다. |
| `duet_weedduet_tree_exclusive_paths{node="a"} 10` | A에만 있는 경로가 10개입니다. B에서 의도적으로 삭제한 경로도 있을 수 있어 자동으로 복사하면 안 됩니다. |
| `DuetTreeCheckMissing` | 최근 수집은 성공했지만 필수 파일 검사 결과가 없습니다. 실행 옵션과 고정 목록을 점검합니다. |
| `DuetReplicationDegraded` | 복제 확인용 파일 또는 전체 파일 대조에 실패했습니다. 두 결과를 각각 확인합니다. |
| `DuetSampleIncomplete` | [두 지표를 각각 확인](../docs/metric-gap.ko.md)합니다. 수집 결과와 파일 검사 결과를 구분하세요. |
| `DuetCollectorFailed` | 시간 초과, 잘못된 기준 파일, 응답 형식 오류 등을 확인합니다. |

이 검사는 경로, 디렉터리, 길이와 파일 내용을 비교합니다. ACL, S3 메타데이터, 과거 버전과 업무상 일관성은 별도로 검증해야 합니다.
검사 중에도 변경이 일어나면 일관된 결과를 보장할 수 없습니다. 새 기록 구간이 닫힐 때마다 원본을 다시 승인하세요. 경보를 없애려고 기준을 자동 갱신하거나 쓰기를 재개하면 안 됩니다.

## 수집은 성공했는데 내용이 다를 때

[두 VM에서 읽은 파일](https://fjvbn2003.github.io/duet-lab/cases/ko/weedduet.html#one-byte)은 양쪽 모두 100개, 282바이트였습니다. 별도로 둔 사본의 `a-1.txt`에서 `a1`을 `x1`로 바꾸고 대조 목록을 새로 만들었습니다. 그 목록으로 검사했을 때 다음 세 값이 함께 나왔습니다. 아래에서는 공통 라벨을 생략했습니다.

```text
duet_collector_success 1
duet_weedduet_tree_verified 0
duet_fault{reason="tree_mismatch"} 1
```

양쪽 파일은 그대로였습니다. [처음 쓴 내용으로 만든 목록](../examples/weedduet/partition-pair.json)으로 검사하자 양쪽 모두 통과했습니다. 실제 장애에서는 원본과 대조 목록 중 무엇이 달라졌는지 이 지표만으로 알 수 없습니다. 두 사본을 보존하고 변경을 승인한 기록과 대조하세요.

[규칙 시험](rules.test.yml)에서는 이 상태가 2분간 이어지면 `DuetReplicationDegraded`가 발생합니다. `DuetCollectorFailed`는 발생하지 않습니다. 두 VM에서 관측한 값으로 시간을 모의했습니다.

## 서명을 필수로 설정하기

[마감 구간 서명 절차](../docs/signed-window.ko.md)에 따라 원본 JSON, 노드 쌍,
구간, 서명자, 폐기 정책과 기록의 나이를 검증하세요. 수집기는 두 사이트를 읽기
전과 결과를 발행하기 전에 서명 정책을 확인합니다. 고정 목록에서 해당 쌍의
`check="tree"` 항목을 다음처럼 바꾸세요.

```text
duet_expected{tool="weedduet",pair="shop",check="signed_tree"} 1
```

트리 검사 자체가 빠지면 `DuetTreeCheckMissing`이 감지합니다. 최근 수집이
성공하고 트리 결과가 있어도 유효한 서명 지표가 3분간 없으면
`DuetTreeSignatureMissing`이 발생합니다. 폐기된 키나 변조된 입력은 종료 코드
2와 함께 수집 실패로 처리하고 이전 성공 표본을 교체합니다.
`duet_weedduet_tree_reference_signed 1`과 `duet_weedduet_tree_verified 1`을
따로 확인하세요. 승인한 원본과 실제 내용이 다를 수 있습니다. 신뢰하는 서명자
파일은 수신한 자료와 분리해 보관하세요.
