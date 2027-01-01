[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout)

## 설치·업데이트·롤백

`deploy`는 계정별 클라이언트를 선택합니다. 서버 업그레이드와 데이터 복원은 별도로 계획하세요. **두 노드의 역할과 복제가 예상과 다르면 멈춥니다.**

**프록시를 바꾸려면 따로 검토하세요.** RC2에는 HAProxy 예제가 없습니다.
이전 소스에 있던 `backup` 설정은 사람이 확인하기 전에 요청을 B로 옮길 수 있습니다.
[설정 구분하기](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md) · [승인 후 주문 2번 저장하기](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=1)

[![2단계와 4단계 모두 A는 RC2, B는 새 버전입니다. 작업 기록에서 업데이트와 롤백을 구분합니다.](https://fjvbn2003.github.io/duet-lab/rollout.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)

**시험 기록은 12개가 맞는데 11개만 통과했나요?** `Duet/duet-lab`에서 `python3 -B duet-lab doctor --all --evidence .. --lang ko`로 확인하세요. `psql`이 없어도 [pgduet의 시험 기록](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)은 대조할 수 있습니다. RC1·RC2에는 `--all`이 없습니다.

### 반입과 준비

1. [검증 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.ko.md)를 따라 ZIP, 도구 tar, 구성 목록 두 개의 빌드 출처와 해시를 확인합니다. 승인 기록은 반입 파일과 분리합니다.
2. ZIP에는 서버 이미지와 운영 키가 없습니다. 서비스 버전과 CPU 아키텍처를 고른 뒤 승인한 이미지와 인증서를 별도로 준비하세요. Linux 또는 macOS에서 도구별 [필수 항목](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)을 확인합니다.
3. `Duet/duet-lab`에서 작업합니다. `APPROVED_SHA256` 환경 변수에 검토한 **duet-tools.tar**의 SHA-256을 설정합니다. 아래 예는 새 설치입니다. 본인만 쓰는 로컬 경로를 선택하세요.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
)
```

`stage`는 파일을 준비하고 `switch`는 계획만 보여줍니다. `none`은 선택한 버전이 없다는 뜻입니다. 기존 설치에서는 `status`의 선택을 별도 기록과 대조하세요.

### 계획 검토 후에만 적용하기

아래 명령은 새 설치에서 현재 선택이 `none`일 때만 사용합니다. **B에서 먼저** 대상 해시와 도구 목록을 검토하고 승인한 뒤 실행하세요. 이번 단계는 계정의 클라이언트만 활성화합니다. 서비스 쓰기 권한은 바뀌지 않습니다. 마지막 줄은 포함된 PostgreSQL 도구의 버전만 표시합니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

RC2와 이번 시험에 쓴 새 묶음에서 모두 `pgduet 0.1.0`이 나왔습니다. 전환 여부는 그 위에 출력한
**경로 끝의 64자리 해시**로 확인하세요. `deploy path`는 현재 선택이 승인한
tar와 다르면 경로를 출력하지 않고 실패합니다. 그때는 작업을 멈추고
`deploy status --json`의 `active` 값과 승인 기록을 대조하세요.

이름과 버전이 같아도 점검 항목은 달라집니다. 위에서 확인한 경로에서
`bin/pgduet --config /dev/null check --help`를 열어 `--check-drain`을 찾아보세요.
RC2에는 이 옵션이 없습니다. 양쪽의 연결을 직접 세는 방법은
[권한을 회수한 뒤 확정된 주문](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)에 있습니다.

MariaDB를 쓴다면 `bin/mariaduet check --help`에서 `--check-xa`도 확인하세요.
이 옵션도 RC2에는 없습니다. [두 서버에서 같은 주문을 본 사례](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)와
[결과를 읽는 방법](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.ko.md)을 함께 보세요.

### 두 서버 모두 같은 옛 버전이라면

`pgduet 0.1.0`이라는 출력만으로는 B가 새 버전인지 알 수 없습니다. A와 B가 둘 다 RC2에 머물러도 서로의 파일은 같습니다.

RC2 이후 추가한 `deploy compare`로 각 서버에 설치된 파일을 승인한 tar와 대조할 수 있습니다.
두 서버에서 계정과 설치 경로를 확인한 뒤 `deploy status --root "$HOME/duet-clients" --json`을 각각 실행하세요.
성공한 결과를 관리 장비의 개인 폴더에 `a.json`과 `b.json`으로 저장하세요.
파일에는 서버 이름과 수집 시각이 없습니다. 언제 어느 서버에서 받았는지 따로 기록하세요.

새 `main` 묶음의 `Duet/duet-lab`에서 두 파일의 경로를 지정하세요. `APPROVED_SHA256`은 승인 기록에 있는 **tar 전체의 해시**입니다.

```sh
python3 -B duet-lab deploy compare ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a "$HOME/private/a.json" --b "$HOME/private/b.json" --json
```

- `0`이면 두 기록 모두 승인본과 일치합니다. 서비스의 실제 쓰기 권한과 복제 상태는 따로 확인하세요.
- `1`이면 한쪽 이상이 다릅니다. `reports_agree`가 참이어도 `matches_expected`가 거짓일 수 있습니다. `nodes.a`와 `nodes.b`에서 파일별 차이를 확인하세요.
- `2`이면 입력을 확인할 수 없습니다. 대조 결과는 나오지 않습니다.

[시험 기록으로 먼저 해 보기](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md#두-서버가-모두-같은-버전인데-왜-멈춰야-할까요)에서 A에는 없고 B에는 있는 파일을 찾아보세요. 롤백을 검토할 때는 새 Lab에서 `--rc2`와 검증한 RC2 tar, RC2 승인 해시를 사용합니다. 이 명령은 어떤 서버도 변경하지 않습니다.

[A의 서명이 B에 붙으면 어떻게 될까요?](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Signed-clients-KO)

### 두 파일이 모두 A에서 왔다면

`a.json`과 `b.json`이 같은 묶음을 가리킵니다. 그런데 수집 기록을 보니 누구도 B에 접속하지 않았습니다.
A의 파일을 다른 이름으로 한 번 더 저장했다면 어떻게 알아낼까요?

요청 값과 B의 서명자를 확인하세요.
같은 tar가 적혀 있어도 지난 요청의 기록이거나 A의 서명을 복사했다면 결과는 2입니다.

새 묶음에서 이 실습을 실행하면 임시 설치 두 개와 일회용 키를 사용합니다.
OpenSSH의 `ssh-keygen -Y`가 필요합니다. 서버에 접속하지 않습니다.

```sh
python3 -B examples/signed_rollout.py ../duet-tools.tar \
  "${APPROVED_SHA256:?approved tar digest required}"
```

실습의 대조 결과는 차례로 `1, 0, 2, 2`입니다.
실제로 수집할 때는 매번 새 요청 값을 두 서버에 전달하고 각 설치 계정에서 `deploy capture`의 출력을 검토한 뒤 서명합니다.
관리 장비에서 서로 다른 두 공개 키와 허용 시간을 지정해 `deploy compare-signed`를 실행합니다.
[수집과 대조 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md#두-파일이-모두-a에서-왔다면)에서 키와 요청 값의 출처를 확인하세요. 두 명령 모두 RC2 이후에 추가됐습니다.

### 한 대씩 검증하기

**RC2에서 `pgduet serve`가 들어 있는 묶음으로 옮기고 있나요?** 업데이트와
롤백 모두 새 묶음의 Lab에서 실행하세요. RC2의 Lab은 `lib/serve.py`가 들어간
설치를 읽지 못합니다. RC2로 돌아갈 때는 먼저 이 프로그램 없이도 프록시가
원하는 대로 동작할지 확인하세요.

A가 RC2, B가 새 버전이라면 두 가지 경우가 있습니다. B를 방금 교체했다면
B에서 점검을 마친 뒤 A로 넘어갑니다. A를 방금 되돌렸다면 작업 기록과
목표 해시를 확인하고 B를 되돌릴 차례입니다. 현재 버전만으로는 두 경우를
구분할 수 없습니다.

[두 VM에서 직접 해 본 결과](https://github.com/fjvbn2003/duet-lab/blob/main/examples/upgrade-rc2.json)를 보면 B를 RC2로 되돌리고 나서도
새 도구로 만든 사본을 열 수 있었습니다. 복원한 주문 번호는 42번과 43번입니다.
이 시험에서 바꾼 것은 두 서버에서 실행하는 도구입니다. DB 서버를 이전 버전으로
돌릴 수 있는지는 따로 확인해야 합니다.

- [업데이트·롤백 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)를 참고하세요. `deploy path`로 얻은 승인 경로에서 사용할 도구의 버전과 읽기 전용 검사를 실행합니다. 복제와 쓰기 제한을 확인한 뒤 A로 넘어갑니다.
- [전환 결과가 안 보이면](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Switch-output-KO) `status`와 `path`를 다시 조회하세요. 오류가 발생했어도 선택이 바뀌었을 수 있습니다. 예상과 다르면 증거를 남기고 덮어쓰지 마세요.
- 이전 Lab과 tar, 승인 해시를 함께 보관합니다. 되돌릴 때 현재 해시와 이전 해시를 각각 `--from`과 `--to`로 지정해 계획부터 검토합니다. 클라이언트를 되돌려도 이미 적용한 SQL과 데이터는 남습니다.

### 종료 코드가 둘 다 1인데 어느 쪽이 바뀌었을까요?

A와 B에서 RC2 클라이언트를 바꾸는 [시험을 했습니다](https://github.com/fjvbn2003/duet-lab/blob/main/examples/switch-output.json).
두 곳 모두 `deploy switch --apply`가 1로 끝났고 JSON은 한 줄도 오지 않았습니다.

A는 다른 작업이 잠금을 잡고 있어 RC2에 남았습니다. B에서는 새 도구로 바뀌었습니다. 결과를 보낼 때 파이프를 읽는 쪽이 이미 닫혀 있었습니다.
`Switch output failed`가 뜨거나 응답이 끊기면 **다시 적용하지 마세요**.

다른 배포 작업이 끝나면 출력을 받을 수 있는 터미널에서 확인합니다.
업데이트 때 쓴 Lab, 계정, 설치 경로를 그대로 쓰세요. 변경 기록에서 대상 tar의 64자리 해시를 찾아 `APPROVED_SHA256`에 넣습니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin"
)
```

`status`의 `active`를 승인 기록과 대조하세요. 위 시험에서 `path`는 A에서 경로 없이 실패했고 B에서만 경로를 출력했습니다.
결과가 다르거나 확인할 수 없다면 기록을 보존하고 여기서 멈추세요. 서비스의 쓰기 권한은 따로 확인하세요.

### pgduet 두 개가 모두 0.1.0이라면

실행 파일과 SQL을 RC2로 되돌렸지만 `lib/serve.py`가 남았습니다. 이때 `pgduet --version`이 보여 주는 `0.1.0`만으로는 차이를 알아낼 수 없습니다.

[![두 파일을 되돌려도 lib/serve.py가 남으면 RC2와 일치하지 않습니다. 새 폴더의 pgduet은 RC1과 RC2가 같습니다.](https://fjvbn2003.github.io/duet-lab/identify.ko.svg)](https://fjvbn2003.github.io/duet-lab/identify.html?lang=ko)

[세 폴더를 바꿔 보세요](https://fjvbn2003.github.io/duet-lab/identify.html?lang=ko). 실행 파일 하나만 골라 이 기기에서 대조할 수도 있습니다.

폴더를 확인하려면 `identify`가 있는 [Lab 소스](https://github.com/fjvbn2003/duet-lab)에서 실행하세요. RC1·RC2에는 이 명령이 없습니다.
첫 줄은 `../pgduet/bin/pgduet`이 있는 사본, 둘째 줄은 `../Duet` 아래 도구별 폴더 12개를 읽습니다.

```sh
python3 -B duet-lab identify pgduet ../pgduet --expect rc2 --lang ko
python3 -B duet-lab identify all ../Duet --checkouts --lang ko
```

`lib/serve.py (추가)`가 보이면 기존 폴더는 그대로 두세요. 검증한 원본을 빈 폴더에 풀어 다시 확인합니다.
`rc1, rc2`는 두 기록에 같은 파일이 있다는 뜻입니다. 설치본을 구분하려면 ClickHouse, etcd, Valkey도 대조하세요.

[검사 범위와 종료값](https://github.com/fjvbn2003/duet-lab/blob/main/docs/identify.ko.md) · [S3 사본의 메타데이터 확인](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)

---

[시험한 버전과 업그레이드 점검](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [두 서버에서 SQLite 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)
