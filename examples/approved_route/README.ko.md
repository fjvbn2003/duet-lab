# A를 다시 켰다. 주문을 받아도 될까?

[English](README.md) · [처음부터 재생](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=1) · [측정값](observed.json) · [Duet Lab](../../README.ko.md)

A에 주문 2번을 저장하고 B에도 도착한 걸 확인한 뒤 A를 껐습니다. A를 다시 켜자 두 서버 모두 상태 검사를 통과했습니다. 같은 앱 계정으로 두 가지를 해 봤습니다.

- **프록시를 거쳐 A에 연결** — 35번 모두 연결이 끊겼습니다.
- **A에 직접 연결** — `INSERT`가 됐습니다. 방금 쓴 행은 바로 롤백했습니다.

[![A와 B에 주문 1·2번이 있다. A에는 쓰기 권한이 남아 있고 프록시는 HELD 상태다.](../../docs/route-postgres.ko.png)](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4)

`HELD`는 이 프록시를 거치는 연결만 막습니다. 앱에 DB 주소가 따로 설정돼 있거나 오래된 작업 프로세스가 DB에 붙어 있다면 그 경로도 확인해야 합니다. 끊긴 순간에 처리하던 주문은 **먼저 번호로 조회하세요**. 응답을 받지 못한 주문도 이미 저장됐을 수 있습니다.

## 내 컴퓨터에서 확인하기

설치 묶음이 있다면 [주문 2번만 따라 해 보기](#설치-zip에서-2번-주문만-따라-해-보기)부터 시작하세요.

그림만 보려면 [여덟 장면](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=1)을 열고 **재생**을 누르세요. **저장**으로 받은 HTML 한 파일에 한국어와 영어가 모두 들어 있습니다.

직접 실행할 때는 Duet Lab의 `main`을 사용합니다. 이 예제는 RC2를 배포한 뒤에 추가했습니다. 아래 명령은 전부 저장소 최상위 폴더에서 같은 터미널로 실행합니다.

### 이미 HAProxy 설정 파일이 있다면

`pgduet`과 `weedduet`의 예전 예제에는 B로 연결을 넘기는 `backup` 줄이 있습니다.
그대로 쓰면 운영자가 확인하기 전에 B로 요청이 갈 수 있습니다. 새 예제는 처음에 닫혀 있고
앱 요청을 보낼 수 있는 주소는 한 곳입니다. B를 점검하는 것과 B에 쓰기를 허용하는 것은 별개입니다.

관련 파일은 [설치 안내](../../docs/deployment.ko.md)에서 확인하세요. 전체 ZIP을 만들 때
[묶음 검사](../../duet_lab/kit.py)는 `approval.lua`와 `config.py`, 두 저장소의
`examples/routing/haproxy.cfg`를 검토한 버전과 바이트 단위로 대조합니다.
서버에 이미 설치된 설정은 이 검사로 바뀌지 않습니다.

### 설치 ZIP에서 2번 주문만 따라 해 보기

`Duet-offline.zip`을 [출처와 해시를 확인하고](../../docs/deployment.ko.md) 풀었다면
`Duet/duet-lab`에서 실행하세요. 바로 옆의 `pgduet`을 사용합니다. 이 실험은 프록시를
쓰지 않으므로 HAProxy나 Lua를 빌드할 필요가 없습니다. `check_prepared.py`가 없는
RC2나 그림 자료집에서는 [저장된 결과](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko)를 보세요.

테스트용 Mac 또는 glibc 기반 Linux에서 일반 사용자로 실행하세요. 로컬 Docker와
CPython 3.12(x86-64 또는 arm64)가 필요합니다. Python 패키지와 PostgreSQL 16.16
이미지가 없으면 인터넷에서 받습니다. 원격 Docker 환경에서는 실행하지 마세요.

```sh
(
  set -eu
  test -f ../pgduet/bin/pgduet
  test -f examples/approved_route/check_prepared.py
  work=$(mktemp -d /tmp/duet-orders.XXXXXXXX)
  printf '%s\n' "$work"
  python3.12 -m venv "$work/env"
  py="$work/env/bin/python"
  "$py" -I -m pip install --only-binary=:all: --require-hashes --no-deps \
    -r examples/approved_route/requirements.txt
  image=postgres@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084
  docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
  "$py" -B examples/approved_route/check_prepared.py --pgduet ../pgduet \
    --major 16 --report "$work/prepared-16.json"
)
```

`commit`에는 `[1, 2]`가, `rollback`에는 `[1]`이 보여야 합니다. 한 번에 DB 두 대만 켭니다.
첫 번째 쌍을 지운 뒤 다음 쌍을 만들므로 `cleaned`가 두 번 나옵니다.
첫 줄에 출력된 임시 폴더에 가상 환경과 `prepared-16.json`이 남습니다.
필요한 보고서를 따로 보관한 뒤 그 임시 폴더만 지우세요.

여기서 실습을 마쳐도 됩니다. [왜 두 결과가 다른지](#앱-연결-없이-남은-거래) 읽어 보세요.
다음 절부터는 프록시까지 직접 실행하는 별도 실습입니다.

### 먼저 프록시만 돌려 보기

macOS 또는 glibc 기반 Linux, Bash, Python 3.9 이상, C 컴파일러, make, curl, tar와 SHA-256 검사 도구가 필요합니다. macOS에서는 Xcode 명령줄 도구를 사용했습니다.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
work="$(bash examples/approved_route/prepare.sh)" && export PATH="$work/bin:$PATH"
haproxy -vv
python3 -B examples/approved_route/rehearse.py pgduet A --lang ko
```

[준비 스크립트](prepare.sh)는 HAProxy 3.2.31, Lua 5.4.9와 [pgduet의 고정 버전](https://github.com/fjvbn2003/pgduet/tree/7c43941ca9c91937f35e6e56a7ef3ead306cbf7b)에서 쓰는 파일 세 개를 받아 해시를 검사합니다. 일반 사용자로 실행하세요. 빌드와 설정은 새 임시 폴더 안에만 만듭니다. 다운로드나 빌드에 실패하면 여기서 멈추세요. `haproxy -vv`에 `Built with Lua version`과 `Lua 5.4.9`가 나와야 합니다.

이미 같은 HAProxy가 있다면 모의 실습은 마지막 한 줄로 충분합니다. [rehearse.py](rehearse.py)는 로컬에서 상태 응답과 서버의 한 글자 답신을 흉내 냅니다. Docker나 실제 DB가 필요 없습니다. 승인을 취소하고 다시 연결한 뒤, 상대 서버가 사라졌다 돌아오는 동안 열어 둔 연결이 끊기는지도 봅니다.

```text
HELD   양쪽 검사 통과. 아직 연결할 수 없습니다.
OPEN   A 승인 후 클라이언트가 A의 응답을 받았습니다.
HELD   상대 서버가 돌아왔습니다. 기존 연결이 끊겼고 새 연결도 막혀 있습니다.
```

마지막 줄은 `PASS`로 시작합니다. `--expiry`를 붙이면 61초를 더 기다려 오래된 승인 번호가 거부되는지 확인합니다. 다섯 도구에서 A와 B를 한 번씩 선택해 보려면 `python3 -B tests/check_route.py`를 실행하세요.

### PostgreSQL 두 대에서 주문 넣기

여기부터는 위의 `work` 폴더, CPython 3.12와 로컬 Docker가 필요합니다. 아래 설치 명령은 macOS와 glibc Linux의 x86-64·arm64용 패키지 해시를 확인합니다. Docker에 연결할 수 있는 일반 사용자로, 테스트용 컴퓨터에서만 실행하세요. 실습은 `DOCKER_HOST`와 `DOCKER_CONTEXT` 환경 변수가 설정돼 있거나 현재 Docker 연결이 로컬 Unix 소켓이 아니면 중단됩니다.

```sh
python3.12 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -I -m pip install --only-binary=:all: --require-hashes --no-deps -r examples/approved_route/requirements.txt
docker pull postgres@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084
"$py" -B examples/approved_route/postgres.py --pgduet "$work/pgduet" \
  --major 16 --lang ko --report "$work/16.json"
```

이 명령은 PostgreSQL 16.16 이미지의 다이제스트를 지정합니다. 사용 중인 `postgres:16` 태그는 그대로 둡니다. [postgres.py](postgres.py)는 이미지를 직접 받지 않습니다. `--local-tag`를 붙이면 로컬의 `postgres:16` 또는 `postgres:19`로도 실습할 수 있습니다. 그때는 실제 버전이 기록과 다를 수 있습니다.

실습에서는 승인 동작까지 코드로 재현합니다. 이 코드를 실제 서비스의 자동 복구 작업에 연결하지 마세요.

| 장면 | 확인한 사실 |
| --- | --- |
| 1. 처음 시작 | A에 미리 넣은 주문 1번이 B에도 있습니다. A에 쓰기 권한이 있어도 프록시는 닫혀 있습니다. |
| 2. A 승인 | 앱이 주문 2번을 저장한 서버 이름 `A`를 돌려받았습니다. B에서도 같은 주문을 읽었습니다. |
| 3. A 중단 | 프록시가 장애를 감지했습니다. B에 직접 쓴 시험 행은 권한 오류 `42501`로 거절됐습니다. |
| 4. A 복귀 | 상태 검사가 다시 통과해도 프록시는 닫혀 있습니다. A에 직접 쓴 시험 행은 롤백했습니다. |
| 5. 권한 이동 | A를 다시 승인했다가 닫았습니다. 양쪽에서 쓰기가 거부되는지 확인하고 주문을 대조한 뒤 B에만 권한을 줬습니다. 프록시는 아직 A를 가리킵니다. |
| 6. B 선택 | A용 프록시를 종료하고 B용을 시작했습니다. 새 프록시는 닫혀 있습니다. B에 직접 쓴 시험 행도 롤백했습니다. |
| 7. B 승인 | 주문 3번을 저장한 서버는 `B`였습니다. |
| 8. 대조 | 프록시를 닫고 B의 권한을 거뒀습니다. 두 서버에서 주문 번호와 외래 키를 확인했습니다. |

```text
A = B · orders [1, 2, 3] · moves 0 · FK OK
PASS · cleaned
```

1·3·4·5·6번 장면마다 연결을 35번씩 시도했습니다. 한 버전에서 끊긴 연결은 총 175건입니다. 앱이 새로 저장했다고 확인한 주문은 2번과 3번 두 건입니다. 차단 여부를 시험한 `moves` 테이블은 양쪽 다 비어 있었습니다.

19.0에서도 실행한 뒤 두 결과를 그림에 사용한 [기록](observed.json)과 대조할 수 있습니다.

```sh
docker pull postgres@sha256:a3b48114862b375a73475637947e96ac529f8833eb805f85e9b3c7257e5f03e8
"$py" -B examples/approved_route/postgres.py --pgduet "$work/pgduet" \
  --major 19 --lang ko --report "$work/19.json"
"$py" -B -m handbook.route "$work/16.json" "$work/19.json"
```

`--report`는 정리가 끝난 뒤 새 파일에만 씁니다. 다시 실행할 때는 다른 이름을 쓰세요. 비교할 때는 플랫폼에 따라 달라질 수 있는 이미지 ID를 따로 두고 실제 서버 버전, 도구와 코드 해시, 여덟 단계의 결과를 확인합니다.

### 권한 회수 뒤에 커밋하기

[다섯 번의 조회 결과를 먼저 예측해 보세요](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#drain-ko).

앱이 A에 2번 주문을 입력한 직후 관리자가 쓰기 권한을 회수합니다.
그 앱이 원래 연결에서 `COMMIT`을 보내면 B에 몇 번까지 보일까요?
위에서 준비한 `work`, `py`와 16.16 이미지를 그대로 씁니다.
[이 실습](check_drain.py)은 매번 새 DB 두 개를 만들고 프록시를 거치지 않습니다.

```sh
"$py" -B examples/approved_route/check_drain.py --pgduet "$work/pgduet" \
  --major 16 --lang ko --report "$work/drain-16.json"
```

2번이 양쪽에 보이는 순간에도 A에는 앱 연결이 하나 남습니다. 3번째 줄에서
사라졌다가 4번째 줄에서 다시 생깁니다. 새로 넣는 3번 주문은 매번 양쪽에서
`42501`로 거절됩니다. [그림과 운영 절차](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)를
보며 `stages`의 `visible_orders`와 `login_sessions`를 비교하세요.
19.0 이미지도 받았다면 `--major 19`와 새 보고서 이름으로 반복할 수 있습니다.

두 버전의 결과를 [기록](drain.json)과 대조하려면 19.0의 보고서를 `drain-19.json`으로 저장하고 실행하세요.

```sh
"$py" -B -m handbook.drain "$work/drain-16.json" "$work/drain-19.json"
```

**정리** — 실행마다 컨테이너 두 개(각 512 MiB 제한)와 전용 네트워크 하나를 만들고 종료할 때 지웁니다. 기존 DB 주소나 데이터 폴더를 지정하는 옵션은 없습니다. 강제 종료로 `PASS · cleaned`를 못 봤다면 첫 줄 `Scratch label` 뒤의 값을 통째로 `label` 변수에 넣고 `docker ps -a --filter "label=$label"`과 `docker network ls --filter "label=$label"`로 그 실행만 확인하세요. 보고서를 보관한 뒤 `printf '%s\n' "$work"`로 위치를 확인하고 이번에 만든 빌드 폴더만 지우면 됩니다. 내려받은 이미지는 남습니다.

### 앱 연결 없이 남은 거래

[두 결과를 번갈아 보세요](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko).
[확정한 경우](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&outcome=commit#prepared-ko)와
[취소한 경우](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&outcome=rollback#prepared-ko)를
한 사람씩 맡아도 좋습니다. **세 결과를 한 장에 인쇄**를 누르면 두 사람이 확인한 값과 대조할 수 있습니다.
스크립트를 껐다면 원하는 경우를 직접 선택하세요.

앱이 주문 2번을 입력한 뒤 A에서 거래를 ‘준비됨’ 상태로 남기고 연결을 닫았습니다.
관리자는 쓰기 권한을 거뒀습니다. 다른 연결에서 양쪽을 읽으면 여전히 1번만 보입니다.

| 트랜잭션 관리자의 결정 | A의 앱 연결 | A의 준비된 거래 | 다른 연결에서 읽은 주문 번호 (A와 B) | `--check-drain` |
| --- | ---: | ---: | --- | --- |
| 결정 전 | 0 | 1 | 1 | `a_prepared_transactions` |
| 확정하고 복제를 기다림 | 0 | 0 | 1, 2 | 통과 |
| 별도 실험에서 취소 | 0 | 0 | 1 | 통과 |

마지막 두 줄은 서로 다른 DB 두 쌍에서 나왔습니다. 처음부터 끝까지 B에 남은 앱 연결과 준비된 거래는
매번 0개였습니다. 매번 권한 검사도 통과했고, 새로 3번을 넣으려 하자 A와 B 모두 `42501`로 거절했습니다.
두 실험의 결말을 가르는 건 주문 번호입니다.

위에서 준비한 `work`, `py`와 16.16 이미지를 사용합니다. [실습 코드](check_prepared.py)는
새 컨테이너 두 대에서 첫 실험을 마치고 정리한 뒤 새로 두 대를 띄워 두 번째 실험을 합니다.
`max_prepared_transactions=2`는 이 임시 컨테이너에만 적용합니다. 실습용 앱의 새 연결에서
미리 정한 결정을 재현하며 외부 트랜잭션 관리자와 통신하지 않습니다.

```sh
"$py" -B examples/approved_route/check_prepared.py --pgduet "$work/pgduet" \
  --major 16 --report "$work/prepared-16.json"
```

`commit` 뒤에는 `[1, 2]`, `rollback` 뒤에는 `[1]`이 나옵니다. 두 번 모두 `cleaned`가 나오는지 보세요.
도중에 중단되면 **마지막으로 출력된** `Scratch label`로 위의 정리 절차를 따르세요.
19.0 이미지도 받았다면 두 버전을 [그림에 쓴 기록](prepared.json)과 대조할 수 있습니다.

```sh
"$py" -B examples/approved_route/check_prepared.py --pgduet "$work/pgduet" \
  --major 19 --report "$work/prepared-19.json"
"$py" -B -m handbook.prepared "$work/prepared-16.json" "$work/prepared-19.json"
```

**운영 중이라면** [남은 거래를 조회](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)하고
트랜잭션 관리자의 결정과 앱이 보낸 응답을 대조하세요. 확인할 수 없으면 전환을 멈춥니다.
실습을 따라 운영 DB의 설정을 바꾸거나 거래를 임의로 끝내지 마세요.
[PostgreSQL의 준비된 거래 설명](https://www.postgresql.org/docs/current/sql-prepare-transaction.html)도 참고하세요.

## 운영자가 직접 판단할 때

[설정 생성기](config.py)는 아래처럼 실행하면 텍스트만 출력합니다. `192.0.2.11`과 `192.0.2.12`는 설명용 주소입니다. 설정을 설치하거나 실행 중인 프록시를 바꾸지 않습니다.

```sh
python3 -B examples/approved_route/config.py pgduet A --a 192.0.2.11 --b 192.0.2.12
```

출력에는 목적지가 하나뿐입니다. A에 연결할 수 없어도 B로 바꾸지 않습니다. 이 실습에서는 양쪽의 아래 검사를 모두 통과해야 승인할 수 있습니다. 한쪽이 사라지면 정상인 서버로 가는 길도 닫힙니다. 이 중단을 감당할 수 있는지 먼저 정하세요.

| 도구 | 앱 → 대상 · 검사 포트 | 선택한 서버 | 상대 서버 |
| --- | --- | --- | --- |
| [pgduet](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.ko.md) | 16432 → 5432 · 8432 | `/health`와 `/writer` 성공 | `/health` 성공, `/writer`는 `writer_missing` |
| [mariaduet](https://github.com/fjvbn2003/mariaduet/blob/main/docs/routing.ko.md) | 13307 → 3306 · 8306 | `/health`와 `/writer` 성공 | `/health` 성공, `/writer`는 `not_selected read_only` |
| [valkeyduet](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/routing.ko.md) | 16379 → 6379 · 8009 | `/health`와 `/primary` 성공 | `/health`와 `/replica` 성공 |
| [clickduet](https://github.com/fjvbn2003/clickduet/blob/main/docs/routing.ko.md) | 18123 → 8123 · 8124 | `/read`와 `/lead` 성공 | `/read` 성공, `/lead`는 `not_lead` |
| [weedduet](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.ko.md) | 18888 → 8888 · 8889 | `/health`와 `/filer` 성공 | `/health`와 `/filer` 성공 |

성공 응답은 HTTP 200과 `yes`입니다. 거부 응답은 503과 `no: 사유`입니다. 본문 끝의 줄바꿈과 길이도 검사합니다. 서버가 응답하지 않거나 예상 밖의 사유로 503을 보냈다면 승인을 보류합니다.

- PostgreSQL에서는 양쪽 `serve`에 같은 `--app-role`을 지정합니다. `writer_missing`은 관리 대상 중 적어도 한 테이블에 권한이 부족하다는 뜻입니다. 모든 테이블의 쓰기를 막았는지 따로 확인해야 합니다.
- MariaDB에서는 두 `serve`에 같은 `--writer 1` 또는 `--writer 2`를 지정하고 상대 서버의 읽기 전용 상태를 확인합니다. 이 기능은 RC2에 없습니다.
- SeaweedFS의 두 filer는 모두 쓰기를 받을 수 있습니다. 앱의 직접 접근을 따로 막아야 합니다. 다른 도구도 백그라운드 작업, 관리자 연결, 별도 프록시를 점검하세요.

### 승인 번호는 60초 동안 한 번만 쓴다

포트는 `127.0.0.1`에만 엽니다. 도구마다 별도 프로세스 하나를 사용합니다. [approval.lua](approval.lua)는 `/etc/duet-route/approval.lua`에 두고 `lua-load`로 한 번만 읽어야 합니다. 관리 소켓과 모든 스레드가 같은 상태를 봐야 합니다. `/run/duet-route`는 전용 계정만 접근하도록 `0700`으로, 관리 소켓은 `0600`으로 제한합니다. 이 소켓에는 HAProxy 관리자 권한이 있습니다. 네트워크에 노출하거나 앱과 공유하지 마세요.

아래는 격리된 시험 환경에서 해당 도구의 [HAProxy 관리 소켓](https://docs.haproxy.org/3.2/management.html)에 한 줄씩 보낼 명령입니다. 승인 번호는 접속 인증 수단이 아닙니다.

1. `duet hold`로 새 연결을 막고 연결 중인 세션을 끊습니다. 직접 연결과 대기 중인 재시도도 멈춥니다.
2. `duet status`의 예시 응답은 `HELD pgduet A 192.0.2.11:5432 healthy`입니다. `unavailable`이면 여기서 멈춥니다. `healthy`여도 앱이 받은 응답과 두 서버의 데이터를 주문 번호로 맞춰 봅니다.
3. 다른 서버의 쓰기 경로가 막혔는지, 선택한 서버의 주소와 앱 권한이 맞는지 확인한 뒤 `duet review`를 입력합니다. `REVIEW` 다음의 도구, 노드, 주소를 다시 읽습니다.
4. 그 대상이 맞을 때만 `duet approve pgduet A <방금 받은 번호>`를 입력합니다. `OPEN pgduet A`가 돌아오면 시험 주문 하나를 넣어 양쪽에서 번호를 확인합니다. 결과가 다르면 `duet hold`로 닫습니다.

새 검토 요청, 잘못된 승인 시도, 시간 만료, `hold`, 감지한 장애, 프로세스 재시작은 대기 중인 번호를 무효로 만듭니다. 60초 제한은 승인 번호에 적용됩니다. 이미 열린 경로가 60초 뒤 저절로 닫히지는 않습니다.

B로 바꾸려면 이전 프록시와 그 세션이 모두 종료됐는지 확인한 뒤 B를 지정한 프로세스 하나만 시작합니다. 이전 프로세스가 남는 무중단 재시작은 이 실습에서 다루지 않습니다. 어느 쪽이 마지막 주문을 받았는지 불분명하면 경로를 닫아 둡니다.

상태 검사는 주기적으로 실행됩니다. 검사 사이에 생겼다 사라진 장애, 응답을 받기 전에 끊긴 거래, 프록시를 거치지 않은 쓰기는 그림만으로 판정할 수 없습니다. 이 예제에는 TLS 설정, 독립적인 쓰기 차단 장치, 부하 시험 결과가 없습니다. 실제 서비스에서는 [복구 점검표](../../docs/manual.ko.md)를 기준으로 별도 훈련을 진행하세요.
