# A에 접속할 수 없을 때 B 검증하기

[English](standby.md) · [B만 검사하는 실험](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&view=standby&lang=ko) · [Duet Lab](../README.ko.md)

**장애가 나기 전에 검토한 값을 두 노드와 독립된 곳에 보관하세요.**
B에서 정상적으로 읽더라도 최신 쓰기까지 도착했는지는 알 수 없습니다.
두 노드가 정상일 때 승인한 복구 시점과 대조해야 합니다.

| 확인할 사항 | 필요한 근거 |
| --- | --- |
| 어느 시점까지 복구할 수 있는가 | 승인 후 검증한 사본과 클라이언트가 마지막으로 대조한 요청 ID 또는 오프셋 |
| 기준값을 신뢰할 수 있는가 | 독립 보관한 해시, 대상 주소와 범위, 도구 버전, 시각, 복구 회차 |
| 검증 중 데이터가 바뀌지 않는가 | B의 쓰기 차단, 소비자 격리, 유지보수 작업 중지 |
| 쓰기를 재개해도 되는가 | A의 쓰기 차단을 별도 경로로 확인한 증거, 누락 분석, 운영자의 명시적 승인 |

아래 여섯 도구의 v0.2부터 각각 독립적으로 검증할 수 있습니다. 여러 검증값을 묶으려면
[서명된 기록](#서명된-기록)을 선택해 사용하세요. 어느 절차도 노드를 승격하거나 트래픽을 바꾸지 않습니다.

## 평상시에 준비할 일

1. 신뢰할 수 있는 운영 환경에서 `plan --json`을 검토하고 비공개로 보관합니다.
   계획에는 객체와 브랜치 이름, 내부 URL이 포함될 수 있습니다. SQLite는 B가 요청한
   스냅샷을 검증하고 원본 영수증을 보관하세요.
2. `approval`은 검토한 계획의 `apply`에만 씁니다. 반영 후 `standby_sha256`으로 아래의
   B 단독 검사를 실행하세요. SQLite에서는 검토한 스냅샷의 `sha256`을 사용합니다.
   새 복구 시점이 검증될 때까지 이전 기록을 유지합니다.
3. 클라이언트가 확인한 마지막 요청과 실제 복사 시각을 따로 기록합니다.
   시점별 백업도 보관하고 A에 연결할 수 없는 조건에서 복원을 연습하세요.

## 서명된 기록

`seal --source client --json`의 출력과 독립된 weedduet 디렉터리 기준도 함께
기록할 수 있습니다. 항목 선택과 검증은 [마감 구간 서명하기](signed-window.ko.md)를
참고하세요.

Python 3.9 이상과 [OpenSSH 파일 서명](https://man.openbsd.org/ssh-keygen#ALLOWED_SIGNERS)을 사용합니다.
`python3 -m unittest discover -s tests -p test_checkpoint.py -v`로 일회용 키를 쓰는
오프라인 시험을 실행할 수 있습니다. 아래 예시는 신뢰하는 실행 파일이 `PATH`에 있고
Duet Lab을 내려받은 비공개 환경을 기준으로 합니다. 회차, 이름, 정책과 경로는 조정하세요.

검토 환경에서 `--item`마다 민감하지 않은 이름과 검토한 계획 한 개 또는 스키마 2
SQLite 영수증 한 개를 지정합니다. 먼저 사본과 원본 자료를 검증하세요. `build`는
파일 형식을 확인하고 검증값을 추출합니다. 데이터베이스 접근 권한이나 영수증 인증 키를
사용하지 않으므로 실제로 복사됐는지 판정할 수 없습니다.

```sh
umask 077
./duet-lab checkpoint build --pair shop --window batch-9 \
  --item repo repo.plan.json --item orders B.db.duet.json \
  --out recovery.json
cat recovery.json
```

이름과 도구, 복구용 `expect_sha256`, 원본 파일 전체의 `input_sha256`, 대상 쌍과
회차를 검토 자료와 하나씩 대조합니다. URL, 브랜치 이름, 승인값, SQLite 요청값과
HMAC은 결과에서 제외합니다. 항목 1~64개를 기록하며, 입력은 각각 16 MiB 이하의
일반 파일입니다. 이름은 영문자나 숫자로 시작하고 영문자, 숫자, 마침표, 밑줄, 콜론,
하이픈을 조합해 64자 이내로 정합니다. 항목 이름이 겹치지 않게 하세요.

검토를 마친 운영자가 전용 키로 직접 서명합니다. 개인 키는 별도로 보호하며
Duet Lab에 전달하지 않습니다. 아래 명령은 `recovery.json.sig`를 만듭니다.

```sh
ssh-keygen -Y sign -f "$REVIEW_KEY" \
  -n duet-checkpoint@fjvbn2003.github.io recovery.json
```

복구 환경에는 허용된 서명자 파일을 독립된 신뢰 경로로 미리 배포하세요.
예를 들어 한 줄에 `reviewer namespaces="duet-checkpoint@fjvbn2003.github.io"`,
공백, 검증한 운영자의 OpenSSH 공개 키를 순서대로 적습니다. 신뢰 정책은 백업과
분리합니다. 최신 폐기 키 목록이나 KRL이 있다면 `--revoked-keys FILE`로 지정하세요.
JSON과 서명 파일을 옮기고, 사용하기로 한 복구 회차와 필수 항목 목록을 따로 남깁니다.

복구할 때는 서명, 서명자, 대상 쌍, 회차, 경과 시간과 필수 항목을 모두 확인합니다.
신뢰할 수 있는 시계를 사용하세요. 아래 한 시간은 기록 생성 시각을 기준으로 하며,
실제 데이터의 최신성은 따로 확인합니다. 의심스러운 사본에 적힌 회차, 키 목록,
허용 시간을 검증 기준으로 삼지 마세요.

```bash
set -euo pipefail
review=(./duet-lab checkpoint verify recovery.json
  --allowed-signers "$TRUSTED_SIGNERS" --identity reviewer
  --pair shop --window batch-9 --max-age-seconds 3600)
"${review[@]}" --json
REPO_SHA256=$("${review[@]}" --select repo gitduet)
ORDERS_SHA256=$("${review[@]}" --select orders sqliteduet --input B.db.duet.json)
```

`--select`는 성공한 경우에만 해시 하나를 소문자로 출력합니다. `--input`을 추가하면
원본 파일의 모든 바이트와 파일에서 다시 읽은 검증값을 모두 대조합니다. 종료 코드가 0인지
확인하세요. 서명이 유효해도 사본이 오래됐거나 일부만 남아 있을 수 있습니다.
모든 필수 항목과 범위를 B에서 다시 확인하세요. 여러 기록을 묶어도 같은 순간에 복사했다는
보장은 없습니다.

## 도구별 검사

각 도구의 B용 인증 정보와 전송 설정을 사용합니다. 아래 Bash 예시의 변수에는
해당 항목에 대해 독립적으로 검토한 해시를 넣어야 합니다. `audit --json`은 종료 코드가
0이고 `verified`가 `true`여야 합니다. 읽기 실패 시 JSON이 없을 수도 있습니다.
결과가 없거나 예상과 다르거나 읽을 수 없으면 복구를 멈추세요.

### gitduet

```sh
gitduet audit standby.git --expect-sha256 "$REPO_SHA256" \
  --expect-head refs/heads/main --json
```

[Git](https://github.com/fjvbn2003/gitduet/blob/main/README.ko.md)은 보존 대상까지 포함해
검토한 브랜치와 태그, 관련 객체를 확인합니다. `--expect-head`로 로컬 기본 브랜치도
지정할 수 있습니다. LFS, 서브모듈 저장소와 호스팅 설정은 따로 복구합니다.
실험에서는 B의 번들을 모두 지운 뒤 브랜치 하나가 사라진 것을 감지했습니다.

### sqliteduet

```bash
set -euo pipefail
policy=(--pair shop --key-file "$RECEIPT_KEY" --challenge "$(cat request.hex)"
        --expect-application-id 993 --expect-user-version 27 --max-age-seconds 300)
sqliteduet verify B.db "${policy[@]}" --expect-sha256 "$ORDERS_SHA256" >/dev/null
sqliteduet restore B.db "${policy[@]}" --expect-sha256 "$ORDERS_SHA256" --out candidate.db >/dev/null
```

[SQLite](https://github.com/fjvbn2003/sqliteduet/blob/main/README.ko.md)에는 원래의
`B.db.duet.json`, 별도 영수증 키, B에서 따로 보관한 일회용 요청값이 필요합니다.
검증을 통과한 뒤에만 격리된 새 파일로 복원하세요. 허용 시간은 스냅샷을 시작한 시점부터입니다.
두 VM 실험에서는 쓰기 중지 시점의 2,007행 가운데 1,524행이 복원됐습니다.
이후의 커밋은 별도로 대조하세요.

### couchduet

```sh
couchduet audit https://couch-b.example.org/orders \
  --expect-sha256 "$DOCS_SHA256" --json
```

[CouchDB](https://github.com/fjvbn2003/couchduet/blob/main/README.ko.md)는 데이터베이스 URL,
서버 UUID, 영구 삭제 순번, 최종 리비전, 현재 문서와 첨부 파일, B의 기존 삭제 표시를
대조합니다. 실험에서는 변경된 리비전과 새 삭제 표시를 각각 감지했습니다.
충돌과 원본에서의 삭제는 별도로 검토합니다.

### natsduet

```sh
natsduet audit tls://standby.example.org:4222/ORDERS \
  --expect-sha256 "$STREAM_SHA256" --json
```

[NATS JetStream](https://github.com/fjvbn2003/natsduet/blob/main/README.ko.md)은 스트림 식별
정보와 구성, 순번, 주제, 사용자 헤더와 본문을 대조합니다. 메시지 추가와 번호 누락을
각각 감지했습니다. 소비자를 격리한 상태에서 전달 기록과 실제 처리 내역을 확인한 후
재생 여부를 결정하세요.

### s3duet

```sh
s3duet audit https://store-b.example.org/safe-copy --prefix '2026/12/' \
  --expect-sha256 "$OBJECTS_SHA256" --json
```

[S3](https://github.com/fjvbn2003/s3duet/blob/main/README.ko.md)는 선택 범위의 본문 전체를
읽고 대상 URL, 키 목록, 보존한 객체와 선택한 헤더를 검증합니다. 원래의 접두사를
정확히 지정하세요. 메타데이터 변경과 빈 객체 삭제를 각각 감지했습니다.
전체 읽기 비용을 고려하고 버전 이력과 접근 권한은 따로 점검합니다.

### ociduet

```sh
repo=https://registry-b.example.org/recovery/app
ociduet audit "$repo" --expect-sha256 "$IMAGE_SHA256" --json
ociduet export "$repo" --expect-sha256 "$IMAGE_SHA256" --out release.oci.tar --json
```

[OCI](https://github.com/fjvbn2003/ociduet/blob/main/README.ko.md)는 고정한 최상위
다이제스트 아래 모든 구성 요소를 읽습니다. 선택 기능인 `export`는 모든 미디어가 OCI
형식이어야 합니다. 아카이브 해시는 따로 보관합니다. 실험에서는 A를 중지하고 객체
6개를 모두 확인했습니다. 릴리스 서명과 보존 정책도 별도로 확인하세요.

## 복구를 멈춰야 할 때

하나라도 실패하면 두 노드의 이력과 이전 복구 기록을 보존합니다. 의심스러운 사본으로
검증 기준을 다시 만들지 마세요. 격리해 조사하고 신뢰할 수 있는 백업에서 복원한 뒤
[클라이언트 영수증과 대조](reconciliation.ko.md)합니다. 기존 쓰기 노드의 격리가
독립적으로 확인되고 운영자가 대조 결과를 승인할 때까지 쓰기를 차단하세요.
검사에 성공해도 클라이언트가 성공으로 받은 요청이 모두 B에 도착했는지는 알 수 없습니다.
