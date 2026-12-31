[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer)

## 두 서버에서 SQLite 복원하기

A에서 주문 42번과 43번을 백업해 B의 새 파일에 복원합니다. 먼저 다른 요청 번호를 넣어 봅니다. 정상적인 백업이라도 요청 번호가 다르면 거절해야 지난번 사본을 잘못 복원하지 않습니다. 쓰기는 계속 A가 맡습니다.

### 준비물

- 운영 데이터가 없는 두 서버와 전용 일반 계정만 사용하세요. [설치 안내](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO)를 따라 같은 `sqliteduet` 0.2 이상을 고르고, 두 계정의 `$HOME/bin/sqliteduet`에서 실행할 수 있게 준비합니다. 양쪽 모두 Python 3.9 이상, SQLite 3.31 이상이 필요합니다. B에는 OpenSSL도 필요합니다.
- 운영자 PC에 Bash, Python 3.9 이상과 SSH를 준비하세요. `duet-a`와 `duet-b`는 **서로 다른** 호스트를 가리키는 SSH 별칭입니다. 호스트 키와 접속 계정을 먼저 확인합니다. 두 서버의 시계를 동기화하고 로그인할 때 표준 출력에 배너가 나오지 않는지 확인합니다.
- 아래 네 블록은 모두 운영자 PC의 Bash에서 **한 블록씩** 실행합니다. 서버의 셸이 홈 디렉터리에서 시작한다고 가정합니다. 예상 밖의 오류가 나면 다음 단계를 진행하지 마세요.

### 1. 일회용 실습 키 마련하기

PC 메모리에서 임의의 32바이트 키를 생성해 두 계정에 SSH로 보냅니다. 각 서버에 `~/duet-order-drill`을 새로 만듭니다. 기존 폴더가 있으면 중단됩니다. 실습용 키나 데이터를 실제 서비스에 재사용하지 마세요.

```sh
python3 -I - <<'PY'
import secrets, subprocess
key = secrets.token_bytes(32)
for host in ("duet-a", "duet-b"):
    init = """set -eu
    umask 077
    test -x "$HOME/bin/sqliteduet"
    mkdir "$HOME/duet-order-drill"
    cd "$HOME/duet-order-drill"
    cat >receipt.key
    test "$(wc -c <receipt.key)" -eq 32"""
    subprocess.run(["ssh", "-T", host, init], input=key, check=True)
PY
```

### 2. B에서 요청하고 A의 사본 받기

B가 새 난수를 만듭니다. A는 그 값과 데이터 요약을 키로 인증합니다. `A sha256`은 전송 파일의 첫 줄인 영수증을 건너뛰고 **DB 본문만** 계산한 값입니다. 이 작은 예제는 본문을 한 번에 메모리로 읽습니다.

```sh
(
  set -euo pipefail
  ssh -T duet-a 'set -eu; cd "$HOME/duet-order-drill"; python3 -I -' <<'PY'
import sqlite3
db = sqlite3.connect("orders.db")
with db:
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
    db.execute("INSERT INTO orders VALUES (42), (43)")
db.close()
PY
  request=$(ssh -T duet-b 'set -euC; cd "$HOME/duet-order-drill"
    openssl rand -hex 32 >request.hex
    cat request.hex')
  [[ $request =~ ^[a-f0-9]{64}$ ]] || exit 1
  ssh -T duet-a "set -euC; cd duet-order-drill
    ~/bin/sqliteduet snapshot orders.db --out - --pair demo-orders \
      --key-file receipt.key --challenge '$request' >snapshot.frame"
  ssh -T duet-a 'cd "$HOME/duet-order-drill" && python3 -I -' <<'PY'
import hashlib
with open("snapshot.frame", "rb") as frame:
    frame.readline()
    print("A sha256", hashlib.sha256(frame.read()).hexdigest())
PY
  ssh -T duet-a 'cat "$HOME/duet-order-drill/snapshot.frame"' |
    ssh -T duet-b 'set -eu; cd "$HOME/duet-order-drill"
      "$HOME/bin/sqliteduet" receive --out copy.db --pair demo-orders \
        --key-file receipt.key --challenge "$(cat request.hex)" \
        --max-age-seconds 600'
)
```

A의 해시를 별도 기록해 B가 출력한 `sha256`과 비교하세요. 주문 목록과 백업 시점도 따로 확인합니다. 이 예제는 백업 시작 후 600초 안에 복원해야 합니다.

### 3. 다른 요청을 넣으면 거부되는지 확인하기

다음 블록 한 개는 **실패가 정상**입니다. 다른 요청 번호로 검사하면 `receipt identity, size or format is invalid`와 함께 종료 코드 1이 나옵니다. 다른 오류나 성공이 나오면 멈추세요. 원래 `request.hex`는 보존합니다.

```sh
ssh -T duet-b 'set -eu; cd "$HOME/duet-order-drill"
  other=$(openssl rand -hex 32)
  "$HOME/bin/sqliteduet" verify copy.db --pair demo-orders \
    --key-file receipt.key --challenge "$other"'
```

### 4. 검토한 사본만 새 파일로 복원하기

이번 시점의 복원을 승인한 경우 PC의 Bash 변수 `APPROVED_DB_SHA256`에 앞에서 따로 적은 **A의 64자리 소문자 해시**를 넣으세요. `read -r APPROVED_DB_SHA256`을 실행하고 해시만 한 줄로 붙여 넣으면 됩니다. 도구 tar 파일의 해시와 다릅니다. B의 출력에서 자동으로 채우지 마세요.

```sh
(
  set -euo pipefail
  digest="${APPROVED_DB_SHA256:?approved database digest required}"
  [[ $digest =~ ^[a-f0-9]{64}$ ]] || exit 1
  ssh -T duet-b "set -eu; cd duet-order-drill
    ~/bin/sqliteduet restore copy.db --out candidate.db --pair demo-orders \
      --key-file receipt.key --challenge \"\$(cat request.hex)\" \
      --expect-sha256 '$digest' --max-age-seconds 600"
  ssh -T duet-b 'cd "$HOME/duet-order-drill" && python3 -I -' <<'PY'
import sqlite3
db = sqlite3.connect("file:candidate.db?mode=ro", uri=True)
print(db.execute("SELECT id FROM orders ORDER BY id").fetchall())
db.close()
PY
)
```

마지막 줄이 `[(42,), (43,)]`인지 확인합니다. B의 `candidate.db`는 오프라인 검토용입니다. 이후 쓰기가 들어갔는지는 [요청 기록과 다시 대조](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO)하세요.

### 실습을 마친 뒤

검토가 끝나면 양쪽에서 이번 실습으로 만든 `~/duet-order-drill` 안의 키와 합성 자료를 확인하고 이 실습 전용 폴더만 제거합니다. PC에서 `unset APPROVED_DB_SHA256`을 실행합니다. 중단되면 어느 쪽까지 생성됐는지 확인한 뒤 새 폴더와 새 요청으로 다시 시작합니다.

[두 호스트의 실제 운영 예제](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/README.ko.md)

### `copy.db`만 생기고 전송이 멈췄다면

B에서 `copy.db.duet.json`도 확인하세요. 두 파일은 차례로 생깁니다. 그사이에 전송을 멈추자 주문 42번과 43번은 보였고 `PRAGMA integrity_check(1)`도 `ok`였습니다. 그런데 `check`는 `receipt_invalid`를 반환했고 `restore`는 파일을 만들지 않았습니다.

그림과 영상은 RC2의 결과입니다. `B.db`는 위 실습의 `copy.db`입니다. 이 시험에서 종료 코드 0은 성공, 1은 실패를 뜻합니다.

[![두 주문을 읽을 수 있어도 검증 기록이 없으면 복원이 거부된다. 세 번째 시험에서만 복원됐다.](https://fjvbn2003.github.io/duet-lab/interrupted.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#SQLite-stop-KO)

- **DB만 남았습니다.** 검증 기록을 직접 만들거나 다른 백업에서 가져오지 마세요. 원본을 확인하고 새 경로와 새 요청값으로 다시 받으세요.
- **DB와 검증 기록이 있습니다.** 같은 키와 요청값으로 검증하고, 따로 승인한 해시와 대조하세요. 새 경로에 복원한 뒤 앱의 성공 기록과 비교하세요. 복원 결과인 `candidate.db` 옆에는 검증 기록이 생기지 않습니다.
- **숨은 폴더가 있습니다.** RC2에서는 `.sqliteduet-*/image`에서도 두 주문을 읽었습니다. `B.db`가 생긴 뒤에는 두 이름이 같은 파일을 가리켰습니다. 어느 쪽도 수정하지 마세요. 작업이 끝났는지 확인하고, 작업 폴더도 백업과 함께 보호하세요. A에서 `--out -`을 썼다면 A의 임시 디렉터리도 확인하세요.

[세 사본 비교](https://fjvbn2003.github.io/duet-lab/backup.html?lang=ko) · [36초 영상](https://fjvbn2003.github.io/duet-lab/clips/backup.ko.mp4) · [자막](https://fjvbn2003.github.io/duet-lab/clips/backup.ko.vtt) · [장면별 대본](https://github.com/fjvbn2003/duet-lab/blob/main/docs/clips/backup.ko.md) · [재현 코드](https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite_stop.py) · [세 파일의 관측값](https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite-stop.json)

RC2 ZIP에는 이 실험 코드가 없습니다. [최신 소스](https://github.com/fjvbn2003/duet-lab) 폴더 `duet-lab`과 RC2 압축을 푼 `Duet` 폴더를 나란히 놓으세요. `duet-lab`에서 `python3 -I -B examples/sqlite_stop.py ../Duet/sqliteduet/bin/sqliteduet`을 실행합니다. 세 파일은 모두 `0.2.0`으로 표시됩니다. [내 파일 확인](https://fjvbn2003.github.io/duet-lab/backup.html?lang=ko#version-ko)에서 해시를 비교하세요.

임시 DB로 `snapshot`과 `receive`를 실행하고 자식 프로세스에 `SIGTERM`이나 `SIGHUP`을 보냅니다. 세 시점을 모두 시험하면 `"runs": 12`가 나옵니다. `775bdcea`에서는 작업 폴더가 지워졌지만 이미 저장한 `B.db`는 남았습니다. `SIGKILL`과 정전, 디스크 고장은 시험하지 않았습니다.

---

[설치·업데이트·롤백](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO) · [장애 시 쓰기 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)
