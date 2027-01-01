# duet-lab 기여 안내

[English](CONTRIBUTING.md) · [브랜치와 릴리스](BRANCHING.md) · [비공개 제보](SECURITY.md)

## 두 서버가 같은 결제를 놓쳤을 때

고객은 결제에 성공했다는데 A에도 B에도 내역이 없습니다. 그런데 출력에는
`equal`이라고 나옵니다. 버그인지 판단하려면 무엇과 무엇이 같다는 말인지부터
확인해야 합니다.

[거래 내역에서 영수증을 펼쳐 보세요](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=ko). 그런 다음 저장소 루트에서
아래 두 명령을 실행하세요. Linux나 macOS에서 Python 3.9 이상만 있으면 됩니다.
가상의 결제 네 건을 쓰며 서버에 접속하지 않습니다.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m unittest discover -s tests -p test_ledger.py -k identical_losses -v
```

첫 명령의 출력에서 이 한 줄을 찾으세요.

```text
id	client	a	b	nodes
r-003	ack	missing	missing	equal
```

두 번째 명령은 [다른 거래 여섯 건을 검사하는 시험](tests/test_ledger.py) 한 개를 실행합니다.
여기서는 `r4`가 같은 경우입니다. 두 서버가 서로 다른 건 다섯 건인데
검토할 거래는 여섯 건입니다. [두 기록을 비교하는 부분](duet_lab/ledger.py)에서
`nodes_disagree`와 `exceptions`를 각각 어디서 더하는지 찾아보세요.

작은 수정으로 시작하려면 같은 ID에 두 서버가 **똑같이 잘못된 금액**을 기록한
경우를 추가해 보세요. 고객 영수증과 비교하면 양쪽 모두 `changed`여야 하고
검토할 거래는 한 건 늘어야 합니다. 테스트에 실제 거래 내역을 쓰지 마세요.

## 문서를 고치려면

[Wiki 원본](wiki/)을 포크에서 수정하고 [검색용 안내서를 다시 만드세요](handbook/README.ko.md).
Wiki 편집 권한 없이도 PR을 열 수 있습니다. 실습에서 막혔다면
[복원 실습 후기](https://github.com/fjvbn2003/duet-lab/issues/new?template=tryout.yml)에
공개 예제의 어느 단계에서 결과가 달라졌는지 적어 주세요.

## 시작하기

1. [이슈 목록](https://github.com/fjvbn2003/duet-lab/issues)에서 같은 작업을 확인하세요.
   사용한 버전, 명령, 예상 결과와 실제 결과를 합성 데이터로 적어 주세요.
2. 포크의 최신 `main`에서 작은 작업 브랜치를 만드세요.
3. 아래 오프라인 검사를 먼저 실행하고, 회귀 테스트가 실패하는지 본 뒤 수정하고 다시 실행하세요.
4. 격리된 환경에서 변경 동작을 확인하고 원본의 `main`으로 PR을 보내세요.
   데이터에 미치는 영향, 테스트 결과, 이전 버전 호환성과 되돌리는 절차를 적어 주세요.
   초안 PR로 일찍 피드백을 받아도 좋습니다.

## 오프라인 검사

```sh
python3 -m unittest discover -s tests -v
./duet-lab replay --report sample.html
python3 examples/acknowledgements.py
```

## 최소 통합 검사

테스트 전용 호스트와 계정을 사용하세요. 테스트에서 예약된 이름의 컨테이너,
네트워크, 볼륨이나 임시 파일을 만들고 지울 수 있습니다. 운영 데이터와 인증 정보를 분리하세요.

```sh
./duet-lab run valkey --json trial.json --report trial.html
```

## 안전 기준

서비스 노드는 두 개로 유지합니다. 별도 관찰자는 테스트 결과만 수집합니다.
상태 이상을 감지해도 자동으로 쓰기 노드를 승격하거나 교체하거나 지우지 않습니다.
복구 변경에는 거부되는 경우, 성공하는 경우, 중단 후 재시도를 포함하세요.
판단할 수 없을 때에는 양쪽 원본을 보존하세요. 공개 자료에서 식별자, 인증 정보,
내부 주소와 로컬 경로를 제거하세요. 취약점은 비공개로 제보해 주세요.

### 대화형 실험 화면 바꾸기

`duet_lab/`의 템플릿을 수정한 뒤 아래 명령으로 GitHub Pages에 올릴 파일을
다시 만들고 같은 커밋에 넣어 주세요. 시험은 실험 기록과 소스 버전, 생성한
페이지가 서로 일치하는지 확인합니다.

```sh
python3 -m duet_lab.catalog --build
python3 -m duet_lab.incident
python3 -m duet_lab.tabletop --build
python3 -m duet_lab.controls
python3 -m duet_lab.comparison --build
./duet-lab replay --report docs/index.html --replace
./duet-lab replay examples/restores.json --report docs/recovery.html --replace
python3 -m unittest discover -s tests
```

영어와 한국어 화면 모두 좁은 화면과 키보드로 사용해 보세요. 새 측정값을
추가할 때는 커밋 ID와 예상한 실패, 합성 데이터로 [재현하는 방법](docs/validation.md#field-guide)을 남겨 주세요.

### 복원 검사

[격리 복원 실습](docs/restore.ko.md)에서 이후 요청이 빠진 이전 백업과 모든 요청을
담은 최신 백업을 각각 확인하세요. 두 노드 정리가 끝난 뒤에만 복원 환경을 기동하세요.
엔진 고정 버전이나 실험 내용을 바꿀 때는 macOS와 Linux에서 각각
`./duet-lab restore all --json 새파일.json`을 실행합니다. 결과를 검토한 뒤
`examples/restores.json`과 `examples/restores.linux.json`을 갱신하세요.
실측값을 손으로 바꾸지 마세요.

### 복구 실습 기여하기

[쓰기 전환 실습](docs/manual.ko.md)에서 한 엔진을 골라 네 단계의 모든 선택지를
눌러 보세요. 위험한 선택은 다음 단계로 넘어갈 수 없어야 합니다. 언어를
바꿔도 현재 단계가 유지되고 키보드만으로 결과까지 도달할 수 있어야 합니다.
[실험 원본](examples/handovers.json)의 관측값에 근거해 설명을 작성하고
잘못된 기록을 거부하는 [테스트](tests/test_tabletop.py)를 추가하세요.

단절 시험 결과도 macOS와 Linux에서 각각 `./duet-lab run all --json 새파일.json`으로
생성해 `examples/results.json`과 `examples/results.linux.json`을 검토합니다.
소스 고정값을 바꾸면 [실험 기록 검증 절차](docs/validation.md#operator-exercise)를 따르세요.

### 비교 자료 기여하기

[alternatives.json](duet_lab/alternatives.json)의 두 언어를 함께 수정하세요.
공식 자료를 링크하고 같은 조건에서 실제 대조한 기능과 버전을 명시합니다.
Duet만 시험했다면 다른 도구의 문서상 동작과 관찰 결과를 구분하세요.
기존 방식이 유리한 상황과 도입 비용도 제시하세요. 대조 결과를 바꿀 때는
[재현 절차](docs/compare.ko.md#git과-sqlite-대조-시험-재현)를 실행한 뒤
두 조건 각각에 대해 운영자가 먼저 시험할 일을 한 가지씩 적어 주세요.
페이지를 다시 만들고 브라우저에서 확인하세요. `python3 -m duet_lab.comparison --verify`로
검토한 자료가 지정한 커밋의 파일과 일치하는지도 확인하세요. 이 명령은
GitHub에서 자료를 내려받아 대조합니다. 내려받은 파일은 실행하지 않습니다.

[SQLite 복원 시험](docs/sqlite.ko.md)을 바꿀 때는 거래 순서와 각 복원 파일에서
확인한 주문을 기록하세요. 신뢰하는 Linux x86-64 CI에서 `tests/sqlite-history.sh`는
압축 파일 해시를 확인하고 임시 디렉터리에서 Litestream을 실행합니다.
오프라인 테스트는 기존 기록만 사용합니다.

[Filer 중단 시험](docs/seaweed.ko.md)을 바꿀 때는 전용 로컬 Docker 호스트에서
`./duet-lab compare-seaweedfs --json fresh.json`을 실행하세요. macOS와 Linux
관측값을 분리하고 차이도 남기세요. 직접 읽은 결과와 요약 보고서를 함께 확인하고
예상 손실 수량에 맞춰 기록을 수정하지 마세요. 실제 중단 시험은 main과 비공개
전체 CI에서 실행하고 PR에서는 저장한 자료를 오프라인으로 검사합니다.

[운영자 서명](docs/signed-window.ko.md)을 바꾸면 폐기된 키, 입력 변경, 수집 중
정책 변경도 시험하세요. 테스트에는 일회용 키와 합성 기록을 쓰고 실제 복구 기록이나
키를 제출하지 마세요.

[앱 기록 감시](monitoring/window.ko.md)를 변경하면
`python3 examples/acknowledgements.py --signed --uncertain`와
`(cd monitoring && promtool test rules rules.test.yml)`을 실행하세요.
두 사본에서 같은 주문이 누락된 경우, 서명한 장부를 빠뜨린 경우, 검토가 만료된
경우를 시험합니다. 명령 출력, 지표, 경보 문구에 실제 요청 ID를 넣지 마세요.

[지표가 빠지는 경우](docs/metric-gap.ko.md)를 고칠 때 `up`과 시각은 그대로 두세요.
A의 `duet_healthy`를 빠뜨리고 B만 정상으로 둡니다. A에서 빠진 항목이
`duet_collector_success`로 바뀌어도 경보 대기가 이어져야 합니다.
`(cd monitoring && promtool test rules rules.test.yml)`에서 발동 전후와
정상 복귀를 모두 확인하세요. `metric-gap.json`은 모의 대상에서 관측한 기록입니다.

[두 서버의 역할](monitoring/roles.ko.md)을 고칠 때는 한 서버를 두 번 읽은 경우,
두 응답을 서로 바꾼 경우와 역할 값이 빠진 경우를 각각 시험하세요.
실제 Valkey를 멈춘 기록은 `examples/role-flags.json`에 따로 남겼습니다.
etcd와 ClickHouse의 투표권을 확인한 여섯 장면은 `examples/voting-roles.json`에 있습니다.
기존 기록을 수정하지 말고 새 조건은 `monitoring/rules.test.yml`에 추가하세요.
규칙을 바꾸면 어느 버전으로 관측했는지 검증할 수 있도록 이전 파일과 체크섬을 함께 보관하세요.

[알림 전달](monitoring/notice.ko.md)을 시험할 때는 모의 입력(`examples/role-notices.json`)과
두 VM의 기록(`examples/notice-valkey.json`)을 구분하세요. 로컬에서 알림을 받고 발생 시각과 수신 시각을 각각 기록합니다.
어떤 경보가 해제됐는지, 같은 검토 요청이 남아 있었는지 확인하세요. 웹훅 주소나 접속 정보는 남기지 마세요.

[예약 예제](docs/reservations.ko.md)를 수정할 때는 요청 ID, 주문 ID와 수량을 모두
기록하고 거래 안의 재고와 거래 종료 후의 양쪽 재고를 비교하세요.
`python3 -m duet_lab.order_page`로 오프라인 데모를 검사하고 세 환경의 기록을
검토한 뒤에만 `--build`로 다시 만드세요. 실제 실험은 새 Docker 쌍에서 실행합니다.

[MariaDB와 Valkey의 확인 범위](docs/confirmations.ko.md)를 변경하면
`python3 -m duet_lab.confirmations`를 실행하세요. 행 삽입과 GTID 확인은 같은
연결에서, SET과 두 대기 명령도 같은 연결에서 수행합니다. 상태 검사 직후 값이
바뀔 수 있으므로 첫 정상 응답과 그 뒤의 키 조회를 따로 기록하세요.

[NATS 미러 실험](docs/mirrors.ko.md)은 `python3 -m duet_lab.nats_control`로
세 환경의 기록을 대조합니다. 먼저 도착한 메시지와 B가 중지된 동안 발행된 메시지를
각각 삭제하세요. 지연과 마지막 순번이 같아도 본문과 메시지 개수를 따로 확인해야 합니다.

### 도구 묶음 다시 만들기

시험할 때 쓴 코드와 결과를 같은 저장소에 남기세요. 복제 시험은
`test/results/ubuntu/`, 전송 시험은 `tests/ubuntu/`에 둡니다. 이전 시험과
`examples/rc2/`는 보존합니다. 현재 선택은 `clients.lock.json`과
`examples/client-trials.json`에서 확인할 수 있습니다. PostgreSQL 상태 확인
프로그램을 바꿨다면 두 메이저 버전에서 [주문 실습](examples/approved_route/README.ko.md)을
반복하고 두 VM의 결과를 대조하세요.

소스 변경을 승인한 뒤 [묶음 형식](docs/bundle.ko.md), 고정한 버전, 현장 시험과 개별
해시를 검토하세요. 로컬 체크아웃과 `--fetch`로 각각 만들고 두 파일의 바이트를
비교합니다. 전체와 변경된 도구만 포함한 묶음을 모두 검증하세요. 변조된 묶음은 거부하고
pgduet과 같은 커밋의 `sql/pgduet.sql`과 `lib/serve.py`를 함께 배포합니다. 변경 내용을 검토한 뒤에만
`examples/duet-tools.sha256`을 갱신하세요. 실제 묶음은 Git에 넣지 않습니다.
`python3 tests/verify_bundle.py --checkouts /reviewed`로 해시를 대조한 뒤 각 명령의
`--version`과 `--help`를 실행합니다. 이미 쓰고 있는 루프백 포트에서 `pgduet serve`를
실행했을 때 DB를 조회하기 전에 포트 충돌을 알리는지도 확인합니다.
[Git과 SQLite 실험](docs/copies.ko.md)도 압축을 푼 도구로
함께 실행합니다. 사본이 일치해도 이후 요청은 누락되는 회귀 시험을 유지하세요.
네트워크 도구를 바꾸면 A를 끄고 B를 검사한 뒤, 서명자 폐기와 신뢰할 CA가 없는 조건도
각각 시험하세요. 관측값을 검토한 뒤 `python3 -m duet_lab.catalog --build`로 가이드를 다시 만듭니다.
main에서 다른 CI가 모두 통과한 경우에만
보관 기한이 있는 파일을 게시합니다.

[설치와 롤백](docs/deployment.ko.md)을 바꿀 때는 `tests/test_deploy.py`,
`tests/test_first_run.py`, `tests/verify_bundle.py`를 함께 실행하세요. 준비와 미리보기로
선택이 바뀌지 않는지, 해시가 틀리거나 이전 상태가 바뀌면 중단하는지 확인하세요.
신규 사용자의 SQLite 실습에는 네트워크나 추가 프로그램이 필요하지 않아야 합니다.
서명 대조는 OpenSSH의 `ssh-keygen -Y`가 필요합니다. `tests/test_deploy_signed.py`에서
두 키를 바꾸거나 폐기했을 때 결과가 나오지 않는지 확인하세요. 전체 묶음 검증은
[인수인계 실습](examples/signed_rollout.py)도 일회용 키 두 개로 실행합니다.
차례로 B만 선택, 양쪽 선택, 지난 요청, A 파일 복사에 대한 종료 코드는 `1, 0, 2, 2`입니다.
[배포 묶음 재현 방법](docs/release.ko.md)도 확인하세요.

### `identify`의 시험 기록 확인하기

[pgduet 폴더 세 개](docs/identify.ko.md)를 보고 임시 사본에서 같은 차이를 만들어 보세요.
RC1·RC2에 공통으로 들어 있는 파일은 두 기록이 다 나와야 합니다. 상태 확인 파일이 남아 있으면 RC2와 일치할 수 없습니다.

```sh
python3 -B -m unittest discover -s tests -p 'test_identify*.py'
python3 -B tests/verify_client_checks.py --checkouts ../trial
```

둘째 명령은 `../trial/도구명/bin/도구명`과 PostgreSQL 부속 파일을 읽습니다.
[날짜별 목록](examples/client-checks/2027-01-01/index.json)의 커밋을 쓰세요.
온라인으로 확인하려면 `--checkouts ../trial`을 `--fetch`로 바꾸세요. GitHub에서 소스 파일 14개만 받아 옵니다.
검사기는 클라이언트를 실행하지 않고 로컬 보고서 25개로 요약을 다시 계산합니다.
보고서에는 한 호스트에서 별도로 진행한 비교 실험도 포함돼 있습니다.

새 측정은 날짜별로 분리하고 원본 보고서에 민감한 정보가 없는지 검토하세요.
소스와 보고서의 해시, `duet_lab/identify.py`의 목록 해시, [다시 만든 그림](handbook/README.ko.md)을 확인하세요.
시험 기록을 추가할 때 `clients.lock.json`을 함께 바꾸지 마세요.

### 결과를 확인하지 못한 요청 시험하기

`python3 -m duet_lab.attempts`로 [오프라인 대조](docs/attempts.ko.md)를 실행하세요.
성공과 미확인 기록을 따로 검사하고 서명, 양쪽에 겹치는 ID와 마지막 행 뒤의 파일
교체도 확인하세요. 전용 Docker 장비에서 `--record fresh.json`으로 다시 실행할 수
있습니다. 실제 데이터베이스 응답과 양쪽 읽기를 확인하세요. 원하는 결과를 얻으려고
미확인 요청을 성공 기록으로 옮기거나 두 번째 쓰기를 다시 보내면 안 됩니다.

### 브라우저 검사

대화형 페이지를 바꿨다면 Node.js 20 이상과 Chrome이 있는 환경에서 아래 명령을
실행하세요. 설치된 Chrome의 위치가 다르면 `CHROME_BIN`에 실행 파일 경로를
지정합니다. 테스트 도구 설치에만 npm을 사용합니다. 공개 페이지에 외부
스크립트를 포함하지 마세요. 브라우저는 네트워크를 끈 상태로 페이지를 엽니다.
키보드 조작, 언어 전환, 모바일 레이아웃과 접근성 규칙을 확인합니다.
자동 검사 외에도 직접 키보드와 화면 낭독기로 내용을 확인하세요.

```sh
npm --prefix tests/browser ci --ignore-scripts --no-fund --no-audit
npm --prefix tests/browser test
```
