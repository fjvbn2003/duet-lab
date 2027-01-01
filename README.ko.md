# Duet Lab

[English](README.md) · [브라우저 실습](https://fjvbn2003.github.io/duet-lab/?lang=ko) · [Wiki](https://github.com/fjvbn2003/duet-lab/wiki) · [문서 검색과 오프라인 저장](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko) · [도입 시험](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO) · [CI](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml) · [기여 안내](CONTRIBUTING.ko.md)

두 노드의 복제가 끊겼을 때, 앱이 성공 응답을 받은 요청 중 어디까지 남았는지 확인하는 실험 모음입니다. 쓰기 노드를 자동으로 바꾸지 않습니다. 기존 쓰기 경로를 차단하고 데이터를 대조한 뒤 운영자가 복구를 승인합니다.

[**사본 세 개에서 주문 43번 찾기**](https://fjvbn2003.github.io/duet-lab/backup.html?lang=ko) · 그림을 보고 복원 결과를 예상해 보세요. 영상과 자막까지 파일 하나로 저장할 수 있습니다. 두 사람이 함께 연습할 때는 [교대 수첩](https://fjvbn2003.github.io/duet-lab/shift.html?lang=ko)을 여세요.

## 무결성 검사는 `ok`인데 주문 43번이 없다

주문 42번을 백업한 직후 43번이 들어왔습니다. 첫 백업을 복원하면 `PRAGMA integrity_check(1)`은 `ok`를 반환합니다. 그런데 `SELECT id FROM orders ORDER BY id`로 읽으면 42번만 나옵니다.

[![원본에는 주문 42번과 43번이 있지만 첫 복원본에는 42번만 남았다](docs/diagrams/sqliteduet.ko.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1)

[과정 다시 보기](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1) · [23초 GIF](docs/animations/sqliteduet.ko.gif) · [그림으로 보는 복구 사례 12개](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills-KO) · [도구별 실험 결과](https://fjvbn2003.github.io/duet-lab/cases/ko/)

### 직접 복원하기

Linux 또는 macOS에서 Git, Python 3.9 이상, Python에 포함된 SQLite 3.31 이상을 사용합니다. Docker나 별도 DB 서버는 필요 없습니다.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
python3 -B duet-lab demo --fetch --lang ko
```

`--fetch`는 [지정된 버전](clients.lock.json)의 sqliteduet를 GitHub에서 받아 해시를 확인합니다. 실습이 끝나면 임시 DB와 키를 지웁니다. 실행 결과에서 첫 복원과 두 번째 복원을 비교해 보세요.

```text
2. 첫 백업은 검사에 통과했지만 복원 결과는 주문 42뿐입니다. 주문 43이 빠졌습니다.
3. 두 번째 요청에 첫 백업을 제시하자 거부됐습니다.
4. 다시 백업하고 복원해 주문 42와 43을 모두 확인했습니다.
```

첫 백업의 영수증에는 첫 요청 ID가 들어 있습니다. 새 요청에 이 사본을 보내면 B는 저장을 거부합니다. 복원 뒤에는 앱이 성공으로 기록한 주문 번호와 실제로 읽은 번호를 대조하세요.

**두 번의 백업에 같은 주문이 들어 있다면?** [B에 어떤 파일이 남는지 골라 보세요](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Same-data-KO). 위에서 받은 소스 폴더에서 `python3 -B duet-lab demo --same-data --fetch --lang ko`로 직접 확인할 수 있습니다. RC1과 RC2에는 이 옵션이 없습니다.

주문 두 건이 모두 보이는데도 복원이 거부될 때가 있습니다. [어느 시점에 멈췄는지](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#SQLite-stop-KO) 고르거나 [36초 영상](https://fjvbn2003.github.io/duet-lab/clips/backup.ko.mp4)에서 12초와 19초를 비교해 보세요.

### 인터넷이 없는 곳에서 실습하기

**RC1·RC2에서 s3duet을 쓴다면** 객체 본문이 같아도 매장 번호 같은 메타데이터가 빠질 수 있습니다. [복구 전 확인할 기록](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)을 먼저 읽으세요.

**[오프라인 실습 묶음 받기](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)** · [평가판 v0.1.0-rc.2](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) · [파일 검증](docs/release.ko.md) · [한 단계씩 따라 하기](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)

`Duet-offline.zip`을 검증한 뒤 빈 폴더에 풀고 `Duet/START.html`을 열면 실험 기록을 볼 수 있습니다. 직접 복원하려면 위와 같은 Python과 SQLite 환경에서 **압축을 푼 `Duet` 폴더**로 이동합니다.

```sh
python3 -B duet-lab/duet-lab doctor --evidence . --lang ko &&
python3 -B duet-lab/duet-lab demo --lang ko
```

도구와 과거 시험 기록이 일치하고 준비 검사를 통과하면 임시 DB를 만듭니다.
실패하면 실행을 멈추고 받은 파일을 확인하세요. RC1에는 `--evidence`가 없습니다.

저장소 `main`과 웹에는 그림과 애니메이션이 있습니다. 이 자료는 RC2 배포 뒤에 추가했습니다.
[설치·업데이트·롤백](docs/deployment.ko.md)에서 도구별 준비 사항을 확인하세요.

**두 폴더 모두 `pgduet 0.1.0`이라면** [되돌린 뒤 남은 파일을 찾아보세요](https://fjvbn2003.github.io/duet-lab/identify.html?lang=ko). [폴더에서 도구를 실행하지 않고 확인](docs/identify.ko.md)할 수도 있습니다. `identify` 명령은 `main`에 있으며 RC1·RC2에는 없습니다.

[두 서버 모두 같은 옛 버전이라면](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)에서 1번과 3번을 눌러 보세요. `main`의 `deploy compare`는 각 서버의 설치 기록을 승인한 tar와 대조합니다.

[B의 파일에 A가 서명했다면](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Signed-clients-KO) 어떤 결과가 나올까요? 임시 키 두 개로 [인수인계 실습](docs/deployment.ko.md#두-파일이-모두-a에서-왔다면)을 해 보세요.

팀에서 평가한다면 [두 노드 복구 훈련표](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=ko)로 허용 손실과 복구 시간을 실측값과 대조하세요.

RC1으로 두 호스트를 시험한다면 [Python 버전, ClickHouse 정지 순서, SeaweedFS 파일 대조](docs/release.ko.md#rc1-현장-주의사항)를 먼저 확인하세요.
조직에서 반입을 검토한다면 [서명된 빌드 출처와 두 SBOM](docs/release.ko.md)을 확인하세요.
ZIP용과 도구용 목록에 소스 커밋, 선언한 라이선스, 파일별 해시가 들어 있습니다.

**기존 HAProxy 설정을 쓰고 있다면** [목적지와 승인 조건](docs/deployment.ko.md#haproxy-설정은-따로-확인하세요)을 확인하세요.
`deploy`를 실행해도 프록시 설정은 바뀌지 않습니다.

## 내장 기능만으로 충분할까요?

[조건별 비교 화면](https://fjvbn2003.github.io/duet-lab/compare.html?lang=ko)과
[12개 도구 비교표](docs/compare.ko.md)에서 삭제한 Git 브랜치, 이전 SQLite
백업, 결과가 불확실한 ClickHouse 삽입을 확인하세요. 직접 시험한 동작과
기존 솔루션의 공식 자료, 도입 시 한계를 구분했습니다.
[Git과 SQLite 대조 시험](examples/controls.json)은 컨테이너 없이 실행할 수 있습니다.

[B가 받았다는 응답은 어디까지 보장할까요?](docs/confirmations.ko.md)
MariaDB에서는 수신을 확인해도 행을 읽을 수 없었습니다. Valkey에서는 값이 읽혀도
B의 AOF 동기화 확인이 없었습니다. `python3 -m duet_lab.confirmations`로 두 사례를 대조하세요.

[PostgreSQL 여섯 가지 실험](docs/postgres.ko.md) 중 비동기 복제에서는 성공 응답
직후 B에서 `v1`을 읽었습니다. 대기 서버를 지정한 `remote_apply`에서는 B에
`v2`가 반영될 때까지 클라이언트가 기다렸습니다. 앱에서 한 거래만 `local`로
바꿔도 결과가 달라졌습니다. 복제 대기를 취소하면 `psql`이 경고와 종료 코드
0을 돌려줘도 B에는 `v1`이 남았습니다. 5초 쿼리 제한만으로는 복제 대기가
끝나지 않았습니다. `./duet-lab compare-postgres`로
직접 재현하고 복구 뒤 같은 ID와 새 ID로 각각 요청한 결과를 확인해 보세요.

[주문 52번과 53번](https://fjvbn2003.github.io/duet-lab/cases/ko/pgduet.html#two-clocks)은 둘 다 A에 먼저 쓰고 B에 나중에 썼습니다.
그런데 복제 후 52번에만 A의 값이 남았습니다. 두 서버가 행에 찍은 시각을 비교해 보세요.

[시간이 초과된 주문을 다시 넣어 보세요.](https://fjvbn2003.github.io/duet-lab/orders.html?lang=ko)
요청 ID만 바꾸면 같은 주문을 거부했지만 둘 다 바꾸면 재고 세 개를 더 예약했습니다.
[예약 SQL과 두 호스트 실험](docs/reservations.ko.md)에서 기존 예약 번호를 돌려주는
조건과 발송 대기 기록의 한계를 확인하세요.

[두 백업 사이에 생겼다가 지워진 주문](docs/sqlite.ko.md)은 Litestream에서
삭제 전 트랜잭션 ID로 복원했을 때만 확인할 수 있었습니다. 수동 백업 두 개와
Litestream의 두 복구 지점에서 각각 실제 주문 번호를 확인했습니다.

[SeaweedFS 중단 시험](docs/seaweed.ko.md)에서는 새 하트비트를 받았는데도
B에서 12개 중 2개만 읽힌 경우가 있었습니다. `./duet-lab compare-seaweedfs`로
네 가지 조건을 직접 비교할 수 있습니다.
[두 VM에서 실험한 기록](https://fjvbn2003.github.io/duet-lab/scans.html?lang=ko)에서는 A를 일찍 껐을 때
동기화 중단과 통신 단절의 결과가 달랐습니다. B에서 읽힌 파일을 번호별로 비교해 보세요.

## 인터넷 연결 없이 재생하기

저장소를 내려받은 뒤 브라우저에서 [docs/index.html](docs/index.html)을 열면
됩니다. 외부 스크립트와 추적 코드를 사용하지 않습니다.
[녹화 원본](examples/results.json)에서 직접 HTML 파일을 만들 수도 있습니다.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
./duet-lab replay --report report.html
```

`main`의 재생 화면과 [복원 실습](docs/recovery.html) 아래에서 **전체 기록 보기**를 누르면
파일에 담긴 엔진별 시간을 한 장에 인쇄할 수 있습니다. Esc를 누르면 보던 장면으로 돌아갑니다.
스크립트가 차단된 브라우저에서는 한·영 표가 바로 열립니다. RC2에는 이 기능이 없습니다.

## 외부 접속이 제한된 환경에서 사용하기

[검증한 도구 12개를 묶어 받거나 직접 만드는 방법](docs/bundle.ko.md)을 확인하세요.
일부만 선택할 수도 있습니다. 반입한 파일을 별도 승인 기록과 대조하고 압축을 푼 뒤에도
다시 검사합니다. 패키지 관리자나 루트 권한은 필요하지 않습니다. Duet Lab과 서비스
이미지는 별도로 준비하세요.

```sh
./duet-lab bundle build --fetch --out duet-tools.tar
./duet-lab bundle verify duet-tools.tar --expect-sha256 "$(awk 'NR == 1 {print $1}' examples/duet-tools.sha256)"
```

**이미 설치했다면** [B를 먼저 바꾸고 되돌리는 그림](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Client-rollout-KO)과
[버전별 명령](docs/deployment.ko.md)을 확인하세요. RC2와 이번 묶음은 별개입니다.
RC2에서 새 도구로 넘어갈 때는 롤백까지 새 Lab에서 진행하세요.

## 직접 장애 실험하기

아래는 Valkey에서 연결을 끊은 순간입니다. [여섯 엔진의 재생 화면](https://fjvbn2003.github.io/duet-lab/?lang=ko)에서 조회값과 상태 검사, 경과 시간을 비교할 수 있습니다. [12개 도구 안내](https://fjvbn2003.github.io/duet-lab/tools.html?lang=ko)에는 백업과 전송 실험도 있습니다.

[![분리된 Valkey 노드에서 A는 v2, B는 v1을 반환하는 장면](examples/preview.png)](https://fjvbn2003.github.io/duet-lab/?lang=ko)

별도 Linux 또는 macOS 테스트 환경에 Python 3.9 이상, Bash, OpenSSL,
Unix 소켓으로 연결한 로컬 Docker Engine을 준비하세요. Python 외부 패키지는
필요 없습니다. 처음 실행할 때 [고정된 이미지](engines.lock.json)와 [도구 소스](clients.lock.json)를
받습니다. 별도의 네트워크와 볼륨을 사용하며 각 실행의 이름에 임의 식별자가 붙습니다.

```sh
./duet-lab run valkey --json run.json --report valkey.html
./duet-lab run all --json all.json --report six.html
```

새 출력 이름을 지정하세요. 기존 결과를 바꾸려면 `--replace`가 필요합니다.

| 실행 인자 | 연결이 끊겼을 때 B에서 확인할 동작 | 두 VM에서 재현한 기록 |
| --- | --- | --- |
| `valkey` | 복제본의 GET은 주 노드보다 늦을 수 있습니다. | [valkeyduet](https://github.com/fjvbn2003/valkeyduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=ko&step=3) |
| `postgres` | 논리 복제가 반영되기 전의 행을 읽습니다. | [pgduet](https://github.com/fjvbn2003/pgduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=ko&step=3) |
| `mariadb` | binlog의 변경분이 아직 보이지 않을 수 있습니다. | [mariaduet](https://github.com/fjvbn2003/mariaduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko&step=3) |
| `seaweedfs` | 반대쪽 파일러에서 이전 파일을 받을 수 있습니다. | [weedduet](https://github.com/fjvbn2003/weedduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=ko&step=3) |
| `clickhouse` | 다른 노드에서 추가한 데이터가 로컬 SELECT에 아직 보이지 않습니다. | [clickduet](https://github.com/fjvbn2003/clickduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=ko&step=3) |
| `etcd` | learner에서 직렬화 가능한 읽기를 하면 이전 값이 보일 수 있습니다. | [etcdduet](https://github.com/fjvbn2003/etcdduet/blob/main/test/results/operations.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=ko&step=3) |

같은 소스와 이미지 버전으로 실행한 [macOS](examples/results.json)와
[Ubuntu](examples/results.linux.json) 단절 기록을 비교해 보세요.

### VM 두 대에서 놓치기 쉬웠던 장면

- **[NATS에서 네 번째 메시지가 달랐습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/natsduet.html#ubuntu)** 양쪽 모두 네 건, 대기 수는 0이었습니다.
- **[SeaweedFS 중지 명령은 성공했습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/weedduet.html#ubuntu)** 서버의 종료 코드는 137이었습니다.
- **[SQLite 사본은 1,505번에서 끝났습니다.](https://fjvbn2003.github.io/duet-lab/cases/ko/sqliteduet.html#ubuntu)** 쓰기를 멈췄을 때 원본에는 1,834번까지 있었습니다.

[12개 사례](https://fjvbn2003.github.io/duet-lab/cases/ko/)에서 두 VM의 시험 기록을 열면 그림에 쓰인 값을 대조할 수 있습니다.

## B로 쓰기를 넘겨도 될까요?

**[A가 돌아오면 주문은 어디로 갈까?](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4)**
A에는 주문 2번이 있고 앱의 쓰기 권한도 그대로입니다. 그런데 연결 시도 35번이 모두 끊겼습니다.
[PostgreSQL 두 대에서 직접 확인하기](examples/approved_route/README.ko.md)

**[주문 2번이 두 번 들어갔나요?](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)**
MariaDB 두 대에서 같은 주문을 봤습니다. 취소와 확정 기록을 번갈아 열어 보세요.
대기 건수는 둘 다 0이 됐습니다. 어느 쪽에 2번이 남았을까요?

[36초로 보는 두 실험](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko&scene=1) · [마지막 장면에서 두 목록 비교하기](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko&scene=6)

[![취소 뒤에는 양쪽 모두 1번, 확정 뒤에는 양쪽 모두 1번과 2번을 읽었습니다.](docs/xa-mariadb.ko.png)](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)

[네 가지 결정을 직접 내려 보세요](https://fjvbn2003.github.io/duet-lab/manual.html?lang=ko).
A가 응답하지 않습니다. 마지막 주문이 B에 도착했을까요? A에서 새 주문을
받지 못하게 하려면 무엇을 확인해야 할까요? Valkey, etcd, ClickHouse의
호스트 장애와 PostgreSQL, MariaDB, SeaweedFS S3의
[앱 쓰기 권한 전환](https://fjvbn2003.github.io/duet-lab/manual.html?engine=postgres&lang=ko)을
연습하고 선택할 때마다 이유를 확인할 수 있습니다.

[![A가 응답하지 않고 B에서 첫 번째 값이 보이는 상황에서 복구 결정을 연습하는 화면](examples/manual.png)](https://fjvbn2003.github.io/duet-lab/manual.html?lang=ko)

[운영 절차와 기록 양식](docs/manual.ko.md) ·
[오프라인 실습](docs/manual.html) · [두 호스트 실험 원본](examples/handovers.json)

[A를 실제로 정지한 별도 시험](docs/isolated-writer.ko.md)에서는 성공한 12건 중
B에 2건만 남았습니다. `python3 -m duet_lab.incident`로 세 엔진의 결과를
직접 대조할 수 있습니다. Docker와 인증 정보는 필요 없습니다.

[Valkey가 수락한 208번](https://fjvbn2003.github.io/duet-lab/cases/ko/valkeyduet.html#replica-window)은
B에 없었지만 A에서 복사한 파일에 남았습니다. 209번은 왜 달랐을까요?

## 백업에 어떤 요청이 남았을까?

[etcd 백업 두 개를 나란히 열어 보세요.](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=ko&after=both)
두 파일 모두 20,512바이트입니다. 하나를 복원하니 01과 02만 나왔고, 다른 하나에는
03과 04도 있었습니다. 앱이 성공 응답을 받은 네 건과 대조하면 차이가 보입니다.

PostgreSQL로 직접 해 보려면 [시험 장비를 준비](docs/restore.ko.md)한 뒤 실행하세요.
두 노드를 정리한 뒤 각 백업을 따로 복원합니다.

```sh
./duet-lab restore postgres --json checkpoints.json --report restore.html
```

[엔진별 복원 범위](docs/restore.ko.md)와 [macOS](examples/restores.json) 및
[Ubuntu](examples/restores.linux.json)에서 확인한 결과를 공개합니다.

[청구서 43번은 두 곳 모두 28바이트입니다. 마감이 끝났을까요?](https://fjvbn2003.github.io/duet-lab/cases/ko/s3duet.html#saved-invoice)
빈 마감 파일을 지워도 전체 크기는 같습니다. [로컬에서 다섯 장면을 재현](docs/validation.ko.md#saved-invoice)할 수 있습니다.

[Git에서 처음 승인한 금액 찾기](https://fjvbn2003.github.io/duet-lab/cases/ko/gitduet.html#saved-refs)에서는
현재 브랜치와 태그가 맞아도 이전 주석을 복원하지 못했습니다.
[직접 확인하는 법](docs/validation.ko.md#saved-refs)에 실습용 `gitduet` 버전을 명시했습니다.

## 백업과 전송 실험

[한국어 가이드](https://fjvbn2003.github.io/duet-lab/tools.html?lang=ko)에서 문제 상황과 검증 결과를 전환해 보세요.
아래 도구는 각각 독립적으로 실행합니다. 두 VM의 기록과 검증에 사용한 커밋, 재현 명령을 함께 볼 수 있습니다.

| 저장소 | 실험 내용 | 주의할 점 |
| --- | --- | --- |
| [sqliteduet](https://github.com/fjvbn2003/sqliteduet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=3) | [SQLite · 쓰기를 계속하는 동안 받은 스냅샷 복원](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=ko) | 백업 이후 성공한 요청은 따로 대조 |
| [couchduet](https://github.com/fjvbn2003/couchduet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=ko&step=3) | [CouchDB · 문서 리비전과 첨부 파일 검증](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=ko) | 최종 리비전이 충돌하면 일괄 작업 중단 |
| [natsduet](https://github.com/fjvbn2003/natsduet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=ko&step=3) | [NATS JetStream · 순서가 있는 메시지 재생 재개](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=ko) | 앞부분이 다르면 발행 중단 |
| [s3duet](https://github.com/fjvbn2003/s3duet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=ko&step=3) | [S3 · 보관용 버킷에 없는 객체만 생성](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=ko) | 키 충돌 시 전체 작업 중단 |
| [ociduet](https://github.com/fjvbn2003/ociduet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=ko&step=3) | [OCI · 다이제스트로 멀티 플랫폼 이미지 복사](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=ko) | 태그 이동 시 기존 승인 만료 |
| [gitduet](https://github.com/fjvbn2003/gitduet/blob/main/README.ko.md) · [그림 실습](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko&step=3) | [Git · 베어 저장소의 브랜치 업데이트](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=ko) | 태그 이동이나 브랜치 분기 시 중단 |

**A에 접속할 수 없을 때 B는 믿을 수 있을까요?** [Git 실험](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&view=standby&lang=ko)과
[도구별 검증 절차](docs/standby.ko.md)를 확인하세요. 다섯 도구는 별도 보관한 해시를
기준으로 B만 검사하고, SQLite는 일회용 요청값과 스냅샷을 대조합니다.
`checkpoint`로 서명한 복구 기록을 확인하고 `audit-standby`로 B에서 승인한 항목을 하나씩 검사할 수 있습니다.

[사본 6개가 검증됐는데 요청 6건이 빠졌습니다.](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&view=standby&lang=ko#copies)
A가 중지된 시점부터 수동 복구까지 단계별로 살펴보세요. `python3 -m duet_lab.copies --fetch`로
[Git과 SQLite에서 재현](docs/copies.ko.md)할 수 있습니다. 컨테이너 없이 일회용 서명 키로 실행합니다.

[NATS 미러 두 개의 지연이 0이어도 보관한 메시지는 달랐습니다.](docs/mirrors.ko.md)
B가 멈추기 전에 도착한 메시지와 멈춘 동안에 발행된 메시지를 구분해 확인해 보세요.

모든 도구에서 운영자가 복구를 결정합니다. 두 번째 복사본과 별도로
시점별 백업을 보관하고 실제 업무 데이터의 누락 여부를 확인하세요.
[가이드 검증 방법](docs/validation.ko.md#도구별-기록)도 공개했습니다.

## 169번을 다시 보내도 될까요?

앱 기록은 168번에서 끝납니다. B를 조회하니 168번까지 다 있습니다.
여기서 바로 다시 보냈다면 어떻게 됐을까요?

[![두 번째 실험에서 앱 기록은 168번까지 남았지만, 169번은 A와 B에 각각 한 행씩 있었습니다.](docs/reply.ko.png)](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko)

[실험 2에서 직접 조회하기](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko) · [실험 1의 결과](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko&trial=1&step=3) · [실험 3의 결과](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko&trial=3&step=3)

MariaDB 11.8.10에 한 행씩 쓰는 중에 A를 강제로 멈췄습니다.
실험을 바꾸면 빈 테이블에서 다시 시작한 다른 기록이 나옵니다.
**인쇄**를 누르면 세 번의 결과와 각 조회문을 한 장에 볼 수 있습니다.

## 두 노드에서 함께 사라진 요청 찾기

[결제 r-003은 어디에 있을까?](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=ko) 두 서버의 거래 내역 위에 고객 영수증을 겹쳐 보세요.

노드끼리 일치해도 클라이언트의 성공 응답 기록과 다를 수 있습니다.
[처리가 끝난 구간을 세 자료로 대조](docs/reconciliation.ko.md)하세요.
`python3 examples/acknowledgements.py`를 실행하면 Docker나 네트워크,
실제 데이터 없이 세 가지 불일치 사례를 재현합니다.
한 노드가 사라지면 [남은 노드의 기록만 대조](docs/reconciliation.ko.md#남은-노드만-확인)할 수 있습니다.
따로 보관한 클라이언트 기록의 해시가 필요합니다. 어느 노드가 미확인인지
표시하며 승격을 승인하지 않습니다.

[파일 순서를 바꾸니 주문 43번이 돌아왔습니다](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=ko).
두 전표에서 실제로 읽힌 파일을 찾아보세요. `python3 -B examples/order_43.py`로
두 시점의 SQLite 백업을 복원해 직접 대조할 수 있습니다.

`python3 examples/acknowledgements.py --signed`로 서명 개인키를 보관하지 않고
[승인한 요청 기록](docs/signed-window.ko.md)을 확인해 보세요. 변경을 막은
SeaweedFS 디렉터리의 기준값도 함께 서명할 수 있습니다.

[응답을 받지 못한 요청은 다시 보내도 될까요?](docs/attempts.ko.md)
ClickHouse가 삽입 결과를 알 수 없다고 응답한 뒤 A에서 행을 찾았습니다.
다시 보내지 않아도 나중에 B에 나타났습니다. `python3 -m duet_lab.attempts`로
두 엔진의 사례를 서버 없이 확인하세요. `--uncertain`을 쓰면 두 사본이 일치해도
미확인 요청을 성공 기록과 구분합니다.

## 운영 중인 두 노드 감시하기

`collect`는 읽기 전용 상태 검사를 실행하고 Prometheus 수집용 파일을
원자적으로 교체합니다. 복제 이상과 수집 실패를 구분합니다.
[수집기 설정과 경보 11개](monitoring/README.md)를 참고하세요.
[두 곳 모두 주 서버로 표시됐다면](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pair-roles-KO) 먼저 수집 주소를 대조하세요.
두 주소로 A의 응답을 한 번씩 받은 시험과 [선택 경보 세 가지](monitoring/roles.ko.md)를 확인할 수 있습니다.

**불일치가 해제됐습니다. B는 돌아왔을까요?** [알림 네 통](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Role-notices-KO)을 순서대로 읽어 보세요.
[두 VM에서 A의 Valkey를 중지했을 때](monitoring/notice.ko.md)도 두 수집 주소는 계속 응답했습니다.

[두 서버가 응답해도 상태가 빠진다면](docs/metric-gap.ko.md) 수집 파일과
Prometheus에서 같은 지표를 대조하세요. 빈칸을 0으로 채우면 수집 문제를 복제 이상으로 오인할 수 있습니다.
[예외가 0.5건으로 찍힌 경우](monitoring/window.ko.md#예외가-05건으로-찍혔습니다)도 확인하세요.

[etcd 경보를 지운 뒤 거부된 주문 세 건](https://fjvbn2003.github.io/duet-lab/cases/ko/etcdduet.html#etcd-space)을 따라가 보세요.
RC2의 `status`가 확인용 값을 쓰자 B에서 용량 경보가 다시 울렸습니다. 명령은 0으로 끝났습니다.

`etcdduet expand`로 투표 멤버를 셋으로 늘리면 [세 번째 멤버](monitoring/README.md#etcd-with-three-voting-members)의
상태도 함께 기록합니다. 확장하기 전에 세 서버의 Duet Lab을 먼저 업데이트하세요. 리플레이 화면과 실험은 그대로 두 노드만 다룹니다.
[서명한 앱 기록과 대조](monitoring/window.ko.md)하면 두 서버가 같은 주문을
누락한 경우도 확인할 수 있습니다. 두 서버에 값이 남아 있어도 고객에게 결과가
전달됐는지 확인하지 못했다면 예외로 집계합니다.
SeaweedFS에서 쓰기가 끝난 경로는 [별도로 보관한 원본과 양쪽 파일을 대조](monitoring/tree.ko.md)할 수 있습니다.

## 실험 범위

기록은 한쪽에서만 쓰기를 수행한 실험입니다. 두 노드의 동시 쓰기, 데이터 손실
상한, 서비스 복구 시간, 정족수 보장을 증명하지 않습니다. 경과 시간에는
폴링과 명령 실행 시간이 포함됩니다. [재현 방법과 한계](docs/validation.ko.md).

핵심 서비스는 별도 경로로 이전 쓰기 노드를 격리하고 성공 응답을 받은 요청을
대조하세요. 백업은 격리된 환경에서 복원한 뒤 검증하세요. 자동 승격은 하지
않으며, 운영자 승인 후 트래픽을 재개합니다. [취약점 비공개 제보](SECURITY.md).

[MIT-0 라이선스](LICENSE)
