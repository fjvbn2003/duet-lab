# Duet 도구 설치와 롤백

[English](deployment.md) · [오프라인 묶음 만들기](bundle.ko.md) · [도구 선택](compare.ko.md) · [쓰기 전환 훈련](manual.ko.md)

`deploy`는 이 계정이 사용할 **클라이언트 파일**을 선택합니다. 서비스, 데이터, 테이블, 복제 설정, 라우팅과 실행 중인 작업은 그대로 둡니다. 서비스 노드는 A와 B 두 대로 유지합니다. 상태가 불확실하면 배포를 멈추세요. 복구는 이전 쓰기 서버를 격리하고 누락·중복·결과 미확인 요청을 대조한 뒤 운영자가 결정합니다.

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

## 실제 도구를 사용하기 전

`python3 -B duet-lab doctor --tool pgduet --lang ko`처럼 도구별로 검사하세요. 전체 묶음의 내용과 기본 로컬 준비 사항을 확인합니다. 서버에 접속하거나 외부 프로그램을 실행하지 않습니다. 별도 클라이언트의 버전, 인증, 포트, 디스크 여유와 백업 복원 가능성은 직접 확인하세요.

| 대상 | 별도로 준비할 항목 |
|---|---|
| pgduet | Bash, psql, PostgreSQL 16 이상 두 대와 논리 복제 설정. `--copy-schema`에는 pg_dump도 필요 |
| mariaduet, valkeyduet, clickduet, weedduet, etcdduet | 로컬 기동 시 Docker 또는 Podman, 검토한 서비스 이미지와 비공개 연결. etcdduet 인증서 발급 시 openssl |
| gitduet | Git 2.39 이상과 두 저장소의 접근 권한 |
| sqliteduet | SQLite가 포함된 Python, 기록할 수 있는 별도 경로와 사본 용량 |
| couchduet, natsduet, s3duet, ociduet | 해당 서비스 두 곳, 인증 정보, TLS 신뢰 설정과 도구별 권한 |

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

아래 명령은 `Duet/duet-lab`에서 실행합니다. 이 릴리스와 별도로 검토한 `duet-tools.tar`의 SHA-256을 `APPROVED_SHA256`에 넣으세요. `examples/duet-tools.sha256`은 비교용입니다. 받은 파일만으로 신뢰 여부를 결정하지 마세요.

```sh
root="$HOME/duet-clients"
pin="${APPROVED_SHA256:?approved tar digest required}"
python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
python3 -B duet-lab deploy status --root "$root" --json
python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
```

기존에 없던 경로를 지정하세요. `stage`는 이 버전의 파일 목록·해시·권한과 정규 tar 형식을 검증합니다. 처음 상태는 `none`이며 같은 파일을 다시 준비해도 기존 버전을 덮어쓰지 않습니다. [일부 도구만 만든 묶음](bundle.ko.md)이라면 준비할 때도 동일한 `--tool` 목록과 해당 해시를 사용합니다. `switch`는 기본적으로 계획만 출력합니다. 계획의 `Changed files`는 두 버전에 공통으로 있는 실행 파일과 SQL 중 내용이 바뀐 파일을 표시합니다. `--json`의 `file_sha256`은 현재 선택된 파일의 해시입니다.

## 한 번에 한 호스트씩 적용

```sh
python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin") || exit 1
"$tools/bin/pgduet" --version
```

`path`는 승인한 해시가 현재 선택과 같고 파일이 다시 검증된 경우에만 절대 경로를 출력합니다. 작업마다 한 번만 구해 두세요. 다른 작업자가 버전을 바꿔도 이미 받은 경로는 같은 실행 파일과 SQL을 가리킵니다. `PATH`와 시스템 파일은 수정하지 않습니다. Windows 기본 셸, 공유 파일시스템과 다중 사용자 설치는 시험 범위 밖입니다.

업데이트할 때 새 릴리스의 Lab으로 새 묶음을 먼저 준비하세요. `--from`에 기록해 둔 이전 해시를 넣고 `--to`에 새 해시를 넣어 계획과 변경 사항을 확인한 뒤에만 `--apply`를 붙입니다. 두 곳 모두에서 도구를 쓴다면 B에서 먼저 검사합니다. 역할과 데이터, 복제 상태가 예상과 같을 때 A로 진행하세요. 두 호스트의 선택 변경은 독립적입니다.

## 되돌리기와 중단 후 점검

```sh
old="${PREVIOUS_SHA256:?previously approved tar digest required}"
python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old"
python3 -B duet-lab deploy switch --root "$root" --from "$pin" --to "$old" --apply
python3 -B duet-lab deploy status --root "$root" --json
```

- 도구가 선택에서 빠지면 적용이 거부됩니다. 목록과 영향을 검토한 뒤 `--allow-remove`를 명시하세요. `--to none`도 같은 규칙을 따릅니다. 버전 파일을 삭제하지 않습니다.
- 통신이나 명령이 끊기면 `status`로 확인하고, 예상한 해시와 `path`를 다시 대조하세요. 오류를 받았어도 선택이 이미 바뀌었을 수 있습니다. 이전 `--from`으로 재시도하지 마세요.
- 소유자 전용 로컬 디렉터리에서만 사용하세요. 상위 경로와 같은 계정의 다른 프로세스를 신뢰할 수 있어야 합니다. `flock`으로 Duet 작업을 조율하고 `ACTIVE` 파일 하나를 교체합니다. `status`는 자체 일치 여부만 확인하므로 승인 기록은 별도 보관합니다.
- 변조·링크·권한 변경 또는 중단된 첫 설치가 확인되면 파일을 덮어쓰지 마세요. 증거를 보존하고 신뢰하는 원본에서 새 루트로 다시 준비하세요. 이전 묶음과 해당 Lab 소스를 함께 보관합니다. 실행 파일을 되돌려도 이전에 수행한 DB 변경은 남습니다.

## 두 VM에서 확인한 범위

Rocky Linux 9.8과 rootless Podman 5.8.2에서 Valkey 한 쌍을 사용했습니다. 네트워크를 차단한 설치 프로세스로 Valkey 전용 묶음에서 전체 묶음으로 바꾸고, 다시 전용 묶음으로 돌린 뒤 전체를 재선택했습니다. 전환 전후 프로세스 시작 시각과 역할이 같았고 B의 쓰기는 거부됐습니다. 복제 연결 단절을 감지한 동안 배포를 멈췄습니다. 연결 복구 뒤 네 번의 확인된 쓰기를 A와 B에서 읽었습니다. 두 묶음의 Valkey 실행 파일은 같습니다. 서버 버전 업그레이드와 가용성 보장은 이 시험 범위 밖입니다.

두 번째 [전환 기록](../examples/client-rollout.json)에서는 실제로 실행 파일을 교체했습니다.
[과거 시험 기록](https://github.com/fjvbn2003/duet-lab/blob/f545b85935e4eaf19bf85cb33cf60a80e7198e6a/examples/fieldwork.json)으로
[이전 클라이언트](https://github.com/fjvbn2003/valkeyduet/commit/f36d59b4b10acf3c9afdd6869ef35bf2e8fd3156)를 시험용으로 다시 묶었습니다.
이 묶음을 먼저 설치하고 [현재 클라이언트](https://github.com/fjvbn2003/valkeyduet/commit/49603164562df1a22ace9bb188bbe26217671e5a)가 든 전체 묶음으로 B, A 순서로 전환했습니다.
연결 단절과 복구 뒤 같은 순서로 롤백하고 두 곳을 다시 업데이트했습니다.
연결된 단계마다 각 노드에서 `verify`를 실행하고 실행 파일 해시와 역할, 프로세스를 확인했습니다.
모든 단계에서 B의 쓰기는 거부됐습니다.

### RC1에서 두 노드의 도구 교체하기

[두 호스트 시험 기록](../examples/upgrade-rc1.json)에서는 Ubuntu 24.04 VM 두 대에 [RC1 tar](../examples/fieldwork.sha256)를 설치했습니다. 운영자가 [새 묶음](../examples/duet-tools.sha256)을 양쪽에 준비하고 매번 변경 목록을 확인한 뒤 B, A 순으로 선택했습니다. 바뀐 실행 파일은 `bin/clickduet`, `bin/etcdduet`, `bin/valkeyduet`입니다. 설치 프로세스는 루프백만 있는 환경에서 일반 사용자 권한으로 실행했습니다. 시험용 SQLite 사본은 별도의 시험 제어기가 SSH로 옮겼습니다.

| A의 도구 | B의 도구 | 관찰 결과 |
|---|---|---|
| RC1 | 새 버전 | A가 주문 두 건을 처리했지만 첫 사본은 43번을 쓰기 전에 만든 것입니다. B에서 검사에 통과하고 42번만 복원됐습니다. 새 요청에 같은 사본을 보내자 거부됐고 파일도 생성되지 않았습니다. |
| 새 버전 | 새 버전 | 새로 만든 사본으로 B에서 42번과 43번 모두 복원했습니다. |
| RC1 | RC1 | A, B 순으로 롤백한 뒤 두 번째 사본을 새 파일로 다시 복원해 두 건을 확인했습니다. |

두 VM 모두 잘못된 해시와 다른 버전의 tar, 오래된 전환 요청, 비활성 버전의 경로 요청, 변조한 시험 기록과 설치 파일을 거부했습니다. SQLite 도구는 두 묶음에서 내용이 같았습니다. 이 시험은 도구 선택과 파일 복구를 다룹니다. 실제 데이터베이스 업그레이드 호환성, 쓰기 권한과 고객 요청 보존 여부는 별도 검증이 필요합니다.
