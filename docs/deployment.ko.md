# Duet 도구 설치와 롤백

[English](deployment.md) · [오프라인 묶음 만들기](bundle.ko.md) · [도구 선택](compare.ko.md) · [쓰기 전환 훈련](manual.ko.md)

`deploy`는 이 계정이 사용할 **클라이언트 파일**을 선택합니다. 서비스, 데이터, 테이블, 복제 설정, 라우팅과 실행 중인 작업은 그대로 둡니다. 서비스 노드는 A와 B 두 대로 유지합니다. 상태가 불확실하면 배포를 멈추세요. 복구는 이전 쓰기 서버를 격리하고 누락·중복·결과 미확인 요청을 대조한 뒤 운영자가 결정합니다.

**RC1·RC2에서 s3duet을 쓴다면** 객체 본문이 같아도 매장 번호 같은 메타데이터가 빠질 수 있습니다. [복구 전 확인할 기록](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)을 먼저 읽으세요.

**어떤 파일을 받으셨나요?** [릴리스에서 받는 ZIP](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)은 RC2입니다.
이 파일을 설치할 때는 [RC2 설치 안내](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.2/docs/deployment.ko.md)를 따르세요.
아래 업데이트 예제는 [검토한 main 커밋으로 만든 ZIP](bundle.ko.md#전체-zip-만들기)을 사용합니다.
각 ZIP과 그 안에 들어 있는 Lab, 승인 기록을 함께 보관하세요.

**폴더만 남았다면** 신뢰할 수 있는 Lab의 `identify`로 [도구 파일을 대조하세요](identify.ko.md). RC1·RC2에 들어 있는 pgduet 파일은 같습니다. 이 둘을 구별하려면 ClickHouse·etcd·Valkey도 확인하세요.

**Valkey 커밋이 두 개인 이유** — 받은 ZIP의 `Duet/duet-lab` 폴더를 확인하세요.
[RC2의 `clients.lock.json`](../examples/rc2/clients.lock.json)에서 `valkeyduet`는 `16e3d9c`입니다.
같은 ZIP의 `engines.lock.json`에는 초기 실험에 사용한 `4960316`과 Valkey 이미지 다이제스트가 있습니다.
설치할 파일은 해당 묶음의 `clients.lock.json`과 대조하세요.
[설치 전 검사](bundle.ko.md)에서 다른 버전의 파일을 섞지 마세요.

## HAProxy 설정은 따로 확인하세요

RC2 ZIP에는 HAProxy 설정 파일이 없습니다. `main` 소스를 묶은 ZIP에서
`examples/routing/haproxy.cfg`를 찾았다면 먼저 앱을 어디로 보내는지 확인하세요.

| 설정에서 보이는 항목 | A를 쓸 수 없을 때 |
| --- | --- |
| `server` 두 줄 중 하나가 `backup` | B가 정상으로 보이면 별도 승인 없이 요청이 넘어갈 수 있습니다. |
| 목적지 한 곳과 `approval.lua`, `lua.duet-approved` | 프록시가 장애를 감지하면 경로를 닫습니다. 양쪽이 다시 정상이어도 새 승인을 기다립니다. |

새 묶음의 `test/routing-automatic.cfg`는 이전 동작을 재현하는 시험에만 씁니다.
`deploy`로 도구를 업데이트하거나 롤백해도 실행 중인 프록시와 DB 권한은 바뀌지 않습니다.
[PostgreSQL](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.ko.md#haproxy)와 [SeaweedFS](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.ko.md#haproxy)의 포트와 승인 조건을 확인한 뒤
[모의 실습](../examples/approved_route/README.ko.md)을 해 보세요. 앱이 프록시를 거치지 않고 직접 쓸 수 있는 경로도 조사하세요.

## 처음 내려받았다면

1. [다운로드 안내](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)에서 `Duet-offline.zip`을 선택합니다. GitHub가 생성한 소스 압축 파일에는 다른 저장소 12개와 `duet-tools.tar`가 없습니다. [검증 절차](release.ko.md)를 따라 출처와 해시를 확인한 뒤 새 디렉터리에 푸세요.
2. `Duet/START.html`을 열면 브라우저만으로 여섯 화면을 볼 수 있습니다. 서버에 연결하지 않습니다.
3. Linux 또는 macOS에서 `Duet` 폴더를 열고 아래 명령을 실행하세요. 첫 실습은 Python 3.9 이상과 Python에 포함된 SQLite 3.31 이상만 사용합니다. 관리자 권한, pip, 컨테이너와 인터넷이 필요 없습니다.

```sh
python3 -B duet-lab/duet-lab doctor --evidence . --lang ko &&
python3 -B duet-lab/duet-lab demo --lang ko
```

임시 DB에 주문 42를 넣고 실제 `sqliteduet`으로 백업합니다. 주문 43을 추가한 뒤 첫 백업을 복원하면 42만 나옵니다. 새 요청에 이전 백업을 제출하면 거부됩니다. 다시 백업하고 복원하면 42와 43이 모두 나옵니다. 정상 종료 시 임시 키와 DB를 삭제합니다. 이 실습은 한 호스트에서 작동하며 VM 간 전송을 시험하지 않습니다.

Git으로 Duet Lab만 받은 경우 `python3 -B duet-lab demo --fetch --lang ko`로 시험한 커밋의 SQLite 클라이언트 한 개를 받아 해시를 검증한 뒤 실행할 수 있습니다. `demo`와 `doctor`는 기본적으로 Duet Lab 폴더 바로 바깥의 `duet-tools.tar`를 읽습니다. 위치가 다르면 `--archive 경로`를 추가하세요.

## 도구별 시험 기록 확인

`doctor --help`에 `--evidence`가 표시되는 묶음에서 사용할 수 있습니다. 앞에서 사용한 `Duet` 폴더에서 `cd duet-lab`으로 이동하세요. 아래부터는 `Duet/duet-lab`에서 작업합니다. `..`는 압축을 푼 `Duet` 폴더를 가리킵니다. 도구를 실행하지 않고 로컬 파일을 읽습니다. RC1에는 이 옵션이 없으므로 [RC1 설치 안내](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.ko.md)를 따르세요.

```sh
python3 -B duet-lab doctor --tool sqliteduet --evidence .. --lang ko
```

**두 노드 시험 기록 일치**와 함께 시험 시각, 도구 커밋, 대조한 파일의 해시가 표시됩니다. 기본 실행 환경까지 갖추면 **로컬 검사 통과**가 나옵니다. 검토용 기록은 `--json`을 추가해 받으세요. `sqliteduet` 대신 다른 도구 이름을 넣으면 해당 도구와 시험 기록을 확인합니다. 복제 도구 6개는 재부팅 기록도 확인합니다.

| 결과 | 다음 행동 |
|---|---|
| 묶음 또는 시험 기록 검증 실패 | 중단하세요. 원본 다운로드를 검증한 뒤 새 디렉터리에 통째로 풀고 다시 확인하세요. |
| 기록은 일치하지만 필요한 프로그램이 없음 | 표시된 의존성을 설치하고 같은 명령을 다시 실행하세요. |
| 둘 다 통과 | 격리 환경에서 복원해 보세요. 결과는 선택한 도구 파일과 시험 기록에 한정됩니다. ZIP 전체도 별도로 검증하세요. |

기록은 표시된 시점에 합성 데이터로 얻은 결과입니다. 현재 서버 상태, 실제 고객 요청의 보존 여부나 쓰기 재개 가능 여부는 따로 확인해야 합니다.

### 시험 기록은 12개가 맞는데 왜 11개만 통과했나요?

`doctor --help`에 `--all`이 있으면 `Duet/duet-lab`에서 열두 도구를 한 번에 확인할 수 있습니다. RC1과 RC2에는 이 옵션이 없습니다. 한 도구만 쓴다면 위의 `--tool` 검사를 선택하세요.

```sh
python3 -B duet-lab doctor --all --evidence .. --lang ko
```

`psql`이 실행 경로에 없던 Mac에서 출력 일부를 옮겼습니다.

```text
로컬 검사 통과 11/12
시험 기록 일치 12/12
pgduet        확인 필요 · psql
```

시험 기록을 대조할 때는 PostgreSQL에 접속하지 않습니다. 이 Mac에서 `pgduet`을 쓰려면 `psql`을 준비한 뒤 `--tool pgduet`으로 다시 확인하세요. SQLite 실습만 하려면 `--tool sqliteduet`으로 충분합니다.

- `--all`과 `--tool` 중 하나를 선택합니다. 둘 다 생략하면 SQLite만 검사합니다. 요청한 항목이 모두 통과하면 종료 코드 0, 하나라도 확인이 필요하면 1입니다. 잘못된 옵션 조합은 2입니다.
- `--json`을 붙이면 `tools.pgduet.missing`에서 `["psql"]`을 확인할 수 있습니다. `ready`는 요청한 전체 검사, `tools.pgduet.ready`는 해당 도구의 결과입니다.
- `--evidence`를 지정했을 때 `missing`에 `evidence`가 있으면 그 도구의 기록이나 파일을 검증하지 못했습니다. `duet-tools.tar`가 있으면 묶음 검사부터 실패해 기록 대조를 건너뛰었습니다. 두 경우 모두 `evidence` 값은 `null`입니다. `--evidence`를 생략하면 이 필드가 없습니다.

## 실제 도구를 사용하기 전

`python3 -B duet-lab doctor --tool pgduet --lang ko`처럼 도구별로 검사하세요. 전체 묶음의 내용과 기본 로컬 준비 사항을 확인합니다. 서버에 접속하거나 외부 프로그램을 실행하지 않습니다. 별도 클라이언트의 버전, 인증, 포트, 디스크 여유와 백업 복원 가능성은 직접 확인하세요.

| 대상 | 별도로 준비할 항목 |
|---|---|
| pgduet | Bash, psql, PostgreSQL 16 이상 두 대와 논리 복제 설정. `--copy-schema`에는 pg_dump도 필요 |
| mariaduet, valkeyduet, clickduet, weedduet, etcdduet | 로컬 기동 시 Docker 또는 Podman, 검토한 서비스 이미지와 비공개 연결. etcdduet 인증서 발급 시 openssl |
| gitduet | Git 2.39 이상과 두 저장소의 접근 권한 |
| sqliteduet | SQLite가 포함된 Python, 기록할 수 있는 별도 경로와 사본 용량 |
| couchduet, natsduet, s3duet, ociduet | 해당 서비스 두 곳, 인증 정보, TLS 신뢰 설정과 도구별 권한 |

### etcd 용량 경보가 있었다면

RC2와 [이 저장소의 고정 버전](../clients.lock.json) 모두 `etcdduet status`가 확인용 값을 씁니다.
[두 명령이 성공한 뒤의 기록](cases/ko/etcdduet.html#etcd-space)에서는 복제본의 파일이 한도보다 컸습니다.
복제 지연이 0이어도 양쪽의 파일 크기와 경보, 마지막으로 처리한 주문을 확인할 때까지 쓰기를 보류하세요.

### 쓰기 성공과 복제 확인을 따로 기록하기

[Valkey의 208번 주문](cases/ko/valkeyduet.html#replica-window)은 A가 수락했고 B에는 없었습니다.
연결을 끊고도 한동안 `--require-replica`가 쓰기를 허용했습니다. 대조할 때는 요청 ID, A의 응답,
같은 연결의 `WAIT` 결과, 양쪽에서 읽은 값을 따로 적으세요. 값이 없거나 다르면 자동 재시도와 전환을 보류합니다.

### 전날 마감한 객체를 확인할 때

[그림에서 마감 파일이 사라진 장면을 보세요](cases/ko/s3duet.html#saved-invoice). 양쪽에서 동시에 사라지면 `verify`가 통과합니다.
마감 때 검토한 `standby_sha256`을 별도 보관하고 [B를 그 값과 대조](validation.ko.md#saved-invoice)하세요.
응답이 불완전하거나 마감 대장과 다르면 전환을 보류합니다.

### Git에서 교체할 참조가 있다면

[처음 승인한 700을 찾는 실습](cases/ko/gitduet.html#saved-refs)은 개별 `gitduet` 18b6ed22를 씁니다.
묶음 안의 실행 파일을 교체하지 마세요. [빈 저장소에서 재현하는 절차](validation.ko.md#saved-refs)를 따르세요.
이전 승인도 보존해야 한다면 이전 객체 ID, 태그 대상과 주석을 확인하기 전에는 원본을 폐기하지 마세요.

### 컨테이너가 떴는데 다음 서버로 넘어가도 될까요?

ClickHouse 시험에서 Podman이 `Up`을 표시했을 때도 서버는 아직 시작 중이었습니다.
먼저 로컬 서버에서 쿼리가 되는지 확인하세요. 그다음 `clickduet check --json`으로 상대와
복제 상태를 확인합니다. 트래픽을 열기 전에는 쓰기와 DDL을 멈춘 채
[필수 테이블을 비교](https://github.com/fjvbn2003/clickduet/blob/main/docs/operations.ko.md#필수-테이블-검증)하고
성공으로 응답한 요청과 대조하세요. 확인할 수 없는 항목이 있으면 여기서 멈추세요.
다른 서버의 클라이언트를 교체해도 누락된 행은 돌아오지 않습니다.

### 전송 도중 멈췄다면

재시도를 멈추고 마지막으로 검증한 사본, 당시 승인한 해시와 실패 기록을 보존하세요.
B와 프로세스의 임시 폴더(지정했다면 `TMPDIR`) 양쪽에서 남은 용량, 새 파일을
만들 수 있는 수(inode)와 할당량을 확인하세요. 재시도에 성공해도 임시 파일은 남을 수 있습니다.

| 증상 | 다시 시도하기 전에 |
| --- | --- |
| `sqliteduet check`에 `receipt_invalid`가 표시됨 | 경로, 키와 처음 사용한 요청값을 확인하세요. 부분 파일은 보존하세요. 이전 백업은 당시 영수증으로 검증하고 새 경로에 복원해 주문을 앱 기록과 대조하세요. |
| `gitduet apply` 실패 | 다른 쓰기를 멈추고 객체 저장 공간을 확인하세요. 직전에 승인한 기준으로 `gitduet audit`을 실행한 뒤 `gitduet check`로 A와 B를 비교하세요. 새 계획을 검토한 뒤 적용하세요. |
| 적용 성공 뒤에도 `retained_refs`가 표시됨 | B에만 있는 브랜치와 태그를 확인하세요. A에서 의도한 삭제인지 확인할 때까지 B의 사본을 보존하세요. |

[용량 제한과 남은 파일, 복구 확인 결과](validation.ko.md#저장-공간이-부족할-때)를 참고하세요.
이름만 보고 파일을 지우지 마세요. 처리 결과를 확인하지 못한 요청이 있다면 트래픽 전환을 보류하세요.

## 선택을 변경하기 전 확인

아래 예시는 도구 12개를 담은 tar를 사용합니다. 각 호스트에서 새 묶음의 `Duet/duet-lab`으로 이동하세요. `APPROVED_SHA256`에는 별도로 검토한 **duet-tools.tar**의 SHA-256을 설정합니다. `examples/duet-tools.sha256`과 일치하는지도 확인하세요. ZIP의 해시는 다릅니다.

### 처음 설치할 때

처음에는 이 계정만 쓸 수 있는 빈 경로를 고릅니다. `stage`는 파일 목록, 해시, 권한과 tar 형식을 검사한 뒤 도구를 풀어 둡니다. `switch`에 `--apply`를 붙이기 전까지 현재 선택은 `none`입니다.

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

`Added`에 필요한 도구가 있는지 보세요. 모르는 경로가 있거나 이미 선택된 버전이 있다면 멈추세요. [일부 도구만 담은 묶음](bundle.ko.md)을 준비할 때는 같은 `--tool` 목록과 그 묶음의 해시가 필요합니다.

## 한 번에 한 호스트씩 적용

**처음 설치할 때만** 검토를 마친 뒤 다음 명령을 실행합니다. 마지막 줄은 PostgreSQL 클라이언트 도구의 버전을 확인합니다.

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

`path`는 현재 선택과 승인한 해시가 일치하고 파일 검증이 끝나면 절대 경로를 출력합니다. 한 작업에서 경로를 한 번만 구해 두세요. 도중에 다른 사람이 선택을 바꿔도 이미 받은 경로에는 같은 파일이 남습니다. 시스템 파일과 `PATH`는 바뀌지 않습니다. Windows 기본 셸, 공유 파일시스템과 다중 사용자 설치는 시험하지 않았습니다.

이름과 버전이 같아도 점검 항목은 달라집니다. 위에서 확인한 경로에서
`bin/pgduet --config /dev/null check --help`를 열어 `--check-drain`을 찾아보세요.
RC2에는 이 옵션이 없습니다. 양쪽의 연결을 직접 세는 방법은
[권한을 회수한 뒤 확정된 주문](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)에 있습니다.

MariaDB를 쓴다면 `bin/mariaduet check --help`에서 `--check-xa`도 확인하세요.
이 옵션도 RC2에는 없습니다. [두 서버에서 같은 주문을 본 사례](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)와
[결과를 읽는 방법](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.ko.md)을 함께 보세요.

### 두 서버가 모두 같은 버전인데 왜 멈춰야 할까요?

앞 근무자가 B부터 교체했다고 합니다. 그런데 A와 B 모두 `pgduet 0.1.0`이라고 나옵니다.
두 서버가 모두 옛 묶음을 가리켜도 같은 값이 나옵니다. 각 서버의 선택을 **이번 작업에서 승인한 tar**와 대조하세요.

`deploy compare`는 RC2 공개 후 추가했습니다. 이 명령이 있는 `main` 빌드의 `Duet/duet-lab`에서 실행합니다.
먼저 [A](../examples/deploy-compare/a.json)와 [B](../examples/deploy-compare/b.json)의 시험 기록으로 해 보세요.
두 노드에서 각각 `deploy status --json`으로 얻은 파일입니다.
`APPROVED_SHA256`에는 새 `duet-tools.tar`에 대해 별도로 확인한 값을 사용합니다.

```sh
python3 -B duet-lab deploy compare ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a examples/deploy-compare/a.json --b examples/deploy-compare/b.json --json
```

예제는 **종료 코드 1**이 나와야 합니다. B만 새 묶음과 일치합니다. A에는 `lib/serve.py`가 없고
경로가 같은 파일 13개도 내용이 다릅니다. [다섯 단계 그림](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)에서 2번과 4번을 번갈아 선택해 보세요.
B를 방금 바꿨을 때도, A를 먼저 되돌렸을 때도 이 두 기록은 같습니다.

| 종료 코드 | 질문 | 확인할 것 |
| --- | --- | --- |
| 0 | 두 기록 모두 승인본과 같은가? | `matches_expected`가 참입니다. 실제 실행 중인 프로세스, 복제와 쓰기 권한은 별도로 확인하세요. |
| 1 | 하나라도 다른가? | `nodes.a`와 `nodes.b`에서 `active`와 `missing_files`, `extra_files`, `changed_files`를 읽으세요. `reports_agree`만 참일 수도 있습니다. |
| 2 | 대조를 완료하지 못했나? | 입력 오류입니다. 결과 JSON이 없습니다. tar와 승인 해시, 각 서버에서 가져온 원래 상태 파일을 확인하세요. |

실제 점검에서는 두 호스트에 각각 접속해 올바른 계정과 설치 경로를 확인하세요.
두 서버에서 아래 명령을 각각 실행합니다. 성공하면 저장한 파일의 경로가 나옵니다. 경로가 나오지 않으면 멈추세요. `stage`나 `switch`의 출력은 쓸 수 없습니다.

```sh
(
  umask 077
  dir=$(mktemp -d "$HOME/duet-status.XXXXXXXX") || exit 2
  python3 -B duet-lab deploy status --root "$HOME/duet-clients" --json > "$dir/status.json" &&
    printf '%s\n' "$dir/status.json"
)
```

각 결과를 신뢰하는 경로로 관리 장비에 옮기고 `--a`와 `--b`에 따로 지정하세요.
각 파일은 최대 16 KiB입니다. 심볼릭 링크와 같은 파일을 가리키는 두 경로는 거부합니다.
복사해 둔 예전 기록도 형식은 맞을 수 있습니다. 파일에는 서버 신원과 수집 시각이 없으므로 **어느 서버에서 언제 읽었는지** 따로 남기세요.

이번에는 **같은 두 기록**을 RC2와 대조해 보세요. 새 Lab에서 실행합니다.
`RC2_TAR`는 검증한 RC2 tar의 경로이고, `PREVIOUS_SHA256`은 승인했던 RC2 tar의 해시입니다.

```sh
python3 -B duet-lab deploy compare "${RC2_TAR:?verified RC2 tar required}" --rc2 \
  --expect-sha256 "${PREVIOUS_SHA256:?approved RC2 digest required}" \
  --a examples/deploy-compare/a.json --b examples/deploy-compare/b.json --json
```

종료 코드는 여전히 1입니다. 이번에는 A만 일치하고, B의 `extra_files`에 `lib/serve.py`가 나옵니다.

일부 도구만 든 tar는 `--tool pgduet --tool sqliteduet`처럼 포함된 도구를 빠짐없이 지정합니다.
네트워크 연결, 압축 해제, 설치 변경은 일어나지 않습니다. 결과만으로 다음 서버나 쓰기 노드를 결정하지 마세요.

### 두 파일이 모두 A에서 왔다면

인수인계 폴더에 `a.json`과 `b.json`이 있습니다. 두 기록 모두 승인본과 같습니다.
그런데 B에 접속한 사람은 없었습니다. A의 파일을 복사해 이름만 바꾼 겁니다.
`deploy compare`는 이런 복사본을 구별할 수 없습니다.

`main`의 `deploy capture`와 `deploy compare-signed`로 **이번 확인을 위해 서로 다른 키로 서명한 기록 두 개**를 대조할 수 있습니다.
두 명령과 아래 예제는 RC2 공개 후 추가했습니다. 기존 `status` 출력과는 형식이 다릅니다.
먼저 새 묶음의 `Duet/duet-lab`에서 [임시 실습](../examples/signed_rollout.py)을 실행해 보세요.
전체 도구가 든 tar와 [OpenSSH의 서명·검증 기능](https://man.openbsd.org/ssh-keygen)이 필요합니다.
실습은 임시 설치 경로와 일회용 키를 두 개씩 만들고 종료할 때 지웁니다. 서버에 접속하지 않습니다.

```sh
python3 -B examples/signed_rollout.py ../duet-tools.tar \
  "${APPROVED_SHA256:?approved tar digest required}"
```

| 실습에서 한 일 | 대조 명령의 종료 코드 | 무엇을 확인했나 |
| --- | ---: | --- |
| B에만 새 묶음을 선택 | 1 | B만 승인본과 일치합니다. |
| A도 선택한 뒤 새 요청으로 다시 수집 | 0 | 두 기록 모두 승인본과 일치합니다. |
| 세 번째 요청에 두 번째 기록을 제출 | 2 | 이번 요청과 맞지 않습니다. |
| B의 기록과 서명을 A의 것으로 덮어쓴 사본을 대조 | 2 | B가 서명한 기록을 확인할 수 없습니다. |

위 숫자는 실습 안에서 실행한 네 번의 대조 결과입니다. 네 가지가 모두 예상대로 나오면 실습 프로그램은 0으로 끝납니다.

#### 관리 장비에서 요청 만들기

1. A와 B에 각각 별도 서명 키를 준비합니다. 배포 담당자가 각 키의 공개 키를 독립된 경로로 전달받아
   `$HOME/duet-trust/a.pub`와 `b.pub`에 보관했다고 가정합니다. 보고서에 딸려 온 키를 신뢰 목록에 넣지 마세요.
   파일 하나에는 OpenSSH 형식의 일반 공개 키 한 줄만 둡니다. Ed25519와 ECDSA, RSA를 받을 수 있습니다.
2. 작업 기록에 대상 계정, 두 서버의 설치 경로, 쌍 이름과 승인한 tar 해시를 남깁니다.
   예제의 쌍 이름은 `orders`입니다. **수집할 때마다** 관리 장비에서 새 요청 값을 만들어 기록합니다.

```sh
REQUEST=$(python3 -c 'import secrets; print(secrets.token_hex(32))') &&
  printf '%s\n' "${REQUEST:?new request required}"
```

#### A와 B에서 각각 수집하기

위에서 **같은 요청 값**을 두 서버에 전달하고 각각 `REQUEST`에 설정합니다.
각 설치 계정에서 `NODE`는 A에서 `a`, B에서 `b`로 설정하세요.
`SIGNING_KEY`는 해당 서버에서 관리하는 키의 경로입니다. 먼저 설치 경로와 계정을 확인합니다.

```sh
file=
case "${NODE-}" in
  a|b)
    dir=$(mktemp -d "$HOME/duet-report.XXXXXXXX") &&
      python3 -B duet-lab deploy capture --root "$HOME/duet-clients" \
        --pair orders --node "$NODE" --challenge "${REQUEST:?use the recorded request}" \
        > "$dir/$NODE.json" &&
      cat "$dir/$NODE.json" &&
      file="$dir/$NODE.json"
    ;;
  *) printf '%s\n' 'Set NODE to a or b.' >&2; false ;;
esac
```

출력된 쌍과 노드 이름, 요청 값, `observed_at`(유닉스 시각, 초), 활성 tar와 파일 목록을 검토합니다.
다른 노드의 기록이거나 예전 작업의 요청이면 멈추세요. 확인을 마친 경우에만 같은 셸에서 직접 서명합니다.

```sh
ssh-keygen -Y sign -n duet-client-status@fjvbn2003.github.io \
  -f "${SIGNING_KEY:?local signing key required}" "${file:?review the local record first}"
```

각 서버에서 JSON과 그 옆의 `.sig` 파일만 관리 장비의 새 비공개 폴더에 모읍니다. 두 서버의 개인 키는 그대로 둡니다.
전송 중에 JSON을 다시 저장하거나 개행을 바꾸면 검증할 수 없습니다.

#### 관리 장비에서 대조하기

`REPORTS`는 네 파일을 모은 폴더입니다. `REQUEST`에는 관리 장비가 기록한 원래 값을 사용하세요.
아래 예는 검증이 끝나는 시점에 300초 이하인 기록만 받습니다. 운영 현장의 허용 시간을 정하고 세 장비의 시계를 맞추세요.

```sh
python3 -B duet-lab deploy compare-signed ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a "${REPORTS:?private folder required}/a.json" --b "${REPORTS:?private folder required}/b.json" \
  --a-key "$HOME/duet-trust/a.pub" --b-key "$HOME/duet-trust/b.pub" \
  --pair orders --challenge "${REQUEST:?use the recorded request}" \
  --max-age-seconds 300 --json
```

폐기 목록을 관리한다면 `--revoked-keys`에 별도로 받은 공개 키 목록이나 OpenSSH KRL 경로를 지정합니다.
RC2와 비교하려면 새 Lab에서 `--rc2`를 추가하고 tar와 해시를 모두 RC2의 것으로 바꾸세요.
일부 도구만 묶었다면 `--tool`로 하나씩 지정합니다.

- **0 또는 1**이면 두 서명을 확인했습니다. `nodes.a.signer`와 `nodes.b.signer`는 키 지문입니다.
  `age_seconds`와 노드별 파일 차이를 읽으세요. 두 기록의 내용이 같아도 목표 tar와 다르면 1입니다.
- **2**이면 판정할 수 없습니다. 결과 JSON이 없습니다. 키, 서명, 쌍, 노드, 요청 값과 시각을 다시 확인합니다.
  미래 시각과 기한 초과, 같은 키 두 개는 거부합니다. 서명 없는 비교로 바꿔 진행하지 마세요.

**서명자가 확인한 범위만큼만 알 수 있습니다.** 서명자는 다른 서버의 파일에도 서명할 수 있습니다.
같은 요청 값을 다시 쓰면 기한 안의 이전 기록이 통과할 수 있습니다. 프로그램은 사용한 요청 목록을 저장하지 않습니다.
수집 뒤 활성 경로가 바뀌었거나 기존 프로세스가 계속 실행 중일 수도 있습니다.
작업 직전에 각 호스트의 실제 실행 경로, 복제와 쓰기 권한을 다시 확인하세요. 쓰기 전환은 별도로 승인합니다.

### 기존 설치를 업데이트할 때

[![2단계와 4단계 모두 A는 RC2, B는 새 버전입니다. 작업 기록에서 업데이트와 롤백을 구분합니다.](rollout.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)

[다섯 단계 그림](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)에서 B만 바꾼 시점을 먼저 살펴보세요. `PREVIOUS_SHA256`에는 이전에 승인한 tar의 해시를, `APPROVED_SHA256`에는 새 tar의 해시를 설정합니다. 두 서버 모두 작업에 참여한다면 B에서 시작합니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from "$old" --to "$pin"
)
```

`status`의 `active`를 이전 승인 기록과 대조하세요. `Changed files`는 같은 경로에서 내용이 바뀐 파일입니다. `Added files`와 `Removed files`에는 실행 파일 외에 보조 파일도 나옵니다. RC2에서 이번 묶음으로 이동하면 `lib/serve.py`가 추가됩니다. `file_sha256`은 현재 선택한 파일의 해시입니다.

**B의 변경을 승인한 후** 같은 폴더에서 실행하세요. 역할, 데이터와 복제 상태를 확인한 다음 A에서도 먼저 계획을 검토하세요. 두 서버의 선택은 따로 바뀝니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy switch --root "$root" --from "$old" --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

## 되돌리기와 중단 후 점검

**되돌릴 때도 새 묶음의 Lab을 사용하세요.** RC2의 Lab은 새 `lib/serve.py`가 포함된 설치를 검증할 수 없습니다. 이전 tar는 기존 설치 경로에 준비해 둔 상태여야 합니다. 업데이트 때 쓴 두 환경 변수의 값은 그대로 둡니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old"
)
```

계획에서 시작 해시는 새 버전, 목표 해시는 이전 버전인지 확인하세요. `lib/serve.py`가 목록에서 빠지면 RC2의 `pgduet`에서는 새 상태 확인 기능을 쓸 수 없습니다. 먼저 프록시와 점검 절차가 이전 버전과 맞는지 확인하세요. 작업 기록에 따라 마지막으로 바꾼 서버부터 한 대씩 되돌립니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  old="${PREVIOUS_SHA256:?previously approved tar digest required}"
  test "$old" != "$pin"
  python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$old")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

- 도구가 선택에서 빠지면 적용이 거부됩니다. 목록과 영향을 검토한 뒤 `--allow-remove`를 명시하세요. `--to none`도 같은 규칙을 따릅니다. 버전 파일을 삭제하지 않습니다.
- 통신이나 명령이 끊기면 `status`로 확인하고, 예상한 해시와 `path`를 다시 대조하세요. 오류를 받았어도 선택이 이미 바뀌었을 수 있습니다. 이전 `--from`으로 재시도하지 마세요.
- 소유자 전용 로컬 디렉터리에서만 사용하세요. 상위 경로와 같은 계정의 다른 프로세스를 신뢰할 수 있어야 합니다. `flock`으로 Duet 작업을 조율하고 `ACTIVE` 파일 하나를 교체합니다. `status`는 자체 일치 여부만 확인하므로 승인 기록은 별도 보관합니다.
- 변조·링크·권한 변경 또는 중단된 첫 설치가 확인되면 파일을 덮어쓰지 마세요. 증거를 보존하고 신뢰하는 원본에서 새 루트로 다시 준비하세요. 이전 묶음과 해당 Lab 소스를 함께 보관합니다. 실행 파일을 되돌려도 이전에 수행한 DB 변경은 남습니다.

### 전환 결과가 안 보일 때

[두 VM에서 기록한 값](../examples/switch-output.json)입니다. 두 VM에서 RC2를 선택한 상태로 시작했습니다.
Lab `20b296a1`로 도구를 교체할 때 `python3 -u`로 표준 출력을 버퍼링하지 않았습니다.
[어느 호스트가 바뀌었는지 확인해 보세요](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Switch-output-KO).

| 첫 시험 | `switch` 종료 코드 | `status`의 `active` 앞 8자리 | 대상 tar로 확인한 `path` |
| --- | --- | --- | --- |
| A에서 다른 작업이 잠금을 보유 | 1 | `49cd6b6b` · RC2 | 경로 없음, 종료 코드 1 |
| B에서 출력 파이프를 읽는 쪽이 종료 | 1 | `18df762c` · 새 도구 | 경로 출력, 종료 코드 0 |

두 번째 시험에서는 A의 출력 파이프를 끊었습니다. 이번에는 A만 바뀌었습니다.
이전 Lab에서는 `Broken pipe`가 보였습니다. 새 Lab은 표준 출력이 없거나 이미 닫혀 있으면 적용 전에 멈춥니다.
결과를 쓰거나 버퍼를 비우다 실패하면 `Switch output failed`를 표준 오류로 보냅니다.
터미널 연결까지 끊기면 이 문구도 보이지 않을 수 있습니다.

**업데이트 명령을 반복하지 마세요.** 진행 중인 다른 배포 작업이 끝나면 출력을 받을 수 있는 터미널에서 확인합니다.
업데이트 때 쓴 Lab과 계정, 설치 경로를 그대로 사용하세요. 아래는 기본 경로로 설치한 경우입니다.
`APPROVED_SHA256`에는 변경 기록에서 독립적으로 확인한 대상 tar의 **64자리 전체 해시**를 넣으세요.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin"
)
```

`status`가 실패하면 거기서 멈춥니다. 성공하면 `active`를 승인 기록과 대조하세요.
`path`까지 성공해야 그 시점에 대상 도구가 선택돼 있음을 확인할 수 있습니다.
결과가 다르거나 출력이 없으면 두 호스트의 기록과 오류를 보존하세요. 아직 다음 호스트로 넘어갈 수 없습니다.
롤백 도중이었다면 롤백 대상을 기준으로 확인하세요. 이 명령으로 DB의 쓰기 권한이나 복제 상태를 확인할 수는 없습니다.

## 두 VM에서 확인한 범위

### RC2에서 새 묶음으로

[두 VM의 작업 기록](../examples/upgrade-rc2.json)에서 `selections`의 두 번째와 네 번째 항목을 비교해 보세요.
둘 다 `["RC2", "candidate"]`입니다. 앞 단계가 다릅니다.

| 단계 | A | B | 확인한 내용 |
|---|---|---|---|
| 1 | RC2 | RC2 | 도구 12개를 확인했습니다. 새 파일을 풀어도 양쪽 경로는 그대로였습니다. |
| 2 | RC2 | 새 묶음 | A가 주문 43번을 받기 전에 만든 사본입니다. B에서 42번만 복원됐고, 다음 요청에 이 사본을 보내자 파일이 생기지 않았습니다. |
| 3 | 새 묶음 | 새 묶음 | A에서 다시 백업했습니다. B가 42번과 43번을 모두 복원했습니다. |
| 4 | RC2 | 새 묶음 | A를 되돌렸습니다. 여기서 A를 다시 업데이트하면 롤백을 취소하는 셈입니다. |
| 5 | RC2 | RC2 | B도 되돌린 뒤 3단계에서 만든 사본을 새 파일에 복원했습니다. 두 주문 모두 남았습니다. |

세 번 다 SQLite 무결성 검사는 `ok`였습니다. 43번이 빠진 첫 사본도 마찬가지였습니다.
실제 복원에서는 성공 응답을 보낸 주문을 따로 기록해 두고 복원본과 비교하세요.

Ubuntu 24.04.5에서 일반 계정으로 실행했습니다. 설치와 복원 프로세스에는
루프백만 열어 두고 시험용 사본을 SSH로 옮겼습니다. 각 VM에서 RC2의 보고서 18개와
새 묶음의 보고서 23개를 검사했습니다. 양쪽에서 잘못된 tar 해시, 심볼릭 링크로
지정한 tar, 이미 처리한 `--from` 요청이 거부됐습니다.

**`/state`가 200이면 쓰기를 열어도 될까요?** 새로 설치한 `pgduet serve`를
DB 연결 없이 실행했습니다. `/state`는 200으로 진단 결과를 보냈지만 `/writer`와
`/health`는 503을 보냈습니다. [세 경로의 차이](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.ko.md)를
확인하세요. 이 시험에서는 DB 서버의 버전이나 역할을 바꾸지 않았습니다.

### 이전 시험에서 확인한 Valkey 동작

Rocky Linux 9.8과 rootless Podman 5.8.2에서 Valkey 한 쌍을 사용했습니다. 네트워크를 차단한 설치 프로세스로 Valkey 전용 묶음에서 전체 묶음으로 바꾸고, 다시 전용 묶음으로 돌린 뒤 전체를 재선택했습니다. 전환 전후 프로세스 시작 시각과 역할이 같았고 B의 쓰기는 거부됐습니다. 복제 연결 단절을 감지한 동안 배포를 멈췄습니다. 연결 복구 뒤 네 번의 확인된 쓰기를 A와 B에서 읽었습니다. 두 묶음의 Valkey 실행 파일은 같습니다. 서버 버전 업그레이드와 가용성 보장은 이 시험 범위 밖입니다.

두 번째 [전환 기록](../examples/client-rollout.json)에서는 실제로 실행 파일을 교체했습니다.
[과거 시험 기록](https://github.com/fjvbn2003/duet-lab/blob/f545b85935e4eaf19bf85cb33cf60a80e7198e6a/examples/fieldwork.json)으로
[이전 클라이언트](https://github.com/fjvbn2003/valkeyduet/commit/f36d59b4b10acf3c9afdd6869ef35bf2e8fd3156)를 시험용으로 다시 묶었습니다.
이 묶음을 먼저 설치하고 [당시 시험한 클라이언트](https://github.com/fjvbn2003/valkeyduet/commit/49603164562df1a22ace9bb188bbe26217671e5a)가 든 전체 묶음으로 B, A 순서로 전환했습니다.
연결 단절과 복구 뒤 같은 순서로 롤백하고 두 곳을 다시 업데이트했습니다.
연결된 단계마다 각 노드에서 `verify`를 실행하고 실행 파일 해시와 역할, 프로세스를 확인했습니다.
모든 단계에서 B의 쓰기는 거부됐습니다.

### RC1에서 두 노드의 도구 교체하기

[두 호스트 시험 기록](../examples/upgrade-rc1.json)에서는 Ubuntu 24.04 VM 두 대에 [RC1 tar](../examples/fieldwork.sha256)를 설치했습니다. 운영자가 [RC2 묶음](../examples/rc2/duet-tools.sha256)을 양쪽에 준비하고 매번 변경 목록을 확인한 뒤 B, A 순으로 선택했습니다. 바뀐 실행 파일은 `bin/clickduet`, `bin/etcdduet`, `bin/valkeyduet`입니다. 설치 프로세스는 루프백만 있는 환경에서 일반 사용자 권한으로 실행했습니다. 시험용 SQLite 사본은 별도의 시험 제어기가 SSH로 옮겼습니다.

| A의 도구 | B의 도구 | 관찰 결과 |
|---|---|---|
| RC1 | RC2 | A가 주문 두 건을 처리했지만 첫 사본은 43번을 쓰기 전에 만든 것입니다. B에서 검사에 통과하고 42번만 복원됐습니다. 새 요청에 같은 사본을 보내자 거부됐고 파일도 생성되지 않았습니다. |
| RC2 | RC2 | 새로 만든 사본으로 B에서 42번과 43번 모두 복원했습니다. |
| RC1 | RC1 | A, B 순으로 롤백한 뒤 두 번째 사본을 새 파일로 다시 복원해 두 건을 확인했습니다. |

두 VM 모두 잘못된 해시와 다른 버전의 tar, 오래된 전환 요청, 비활성 버전의 경로 요청, 변조한 시험 기록과 설치 파일을 거부했습니다. SQLite 도구는 두 묶음에서 내용이 같았습니다. 이 시험은 도구 선택과 파일 복구를 다룹니다. 실제 데이터베이스 업그레이드 호환성, 쓰기 권한과 고객 요청 보존 여부는 별도 검증이 필요합니다.
