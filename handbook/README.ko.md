# Duet Wiki에 기여하기

[English](README.md) · [안내서 열기](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko) · [GitHub Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

오프라인에서 읽으려면 제목 위의 **오프라인 저장** 또는 하단의 **안내서 저장**을 선택하세요. 저장한 HTML 파일을 열면 서버 없이도 두 백업을 바꿔 보고 언어 전환, 검색, 인쇄를 할 수 있습니다. ↗ 표시가 있는 링크는 인터넷 연결이 필요합니다. 이 파일에는 설명과 예시가 들어 있습니다. 도구를 실행하려면 [사전 릴리스](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)를 따로 받아 검증하세요.

**PDF를 다른 팀에 보낼 때** 인쇄 설정에서 **머리글과 바닥글**을 끄세요.
이 옵션을 켜면 브라우저가 컴퓨터의 폴더 경로를 종이에 넣을 수 있습니다.
현재 `main`을 기준으로 Chrome에서 저장한 PDF의 실습 링크는 공개 페이지로 연결됩니다.
문서를 연 컴퓨터에서 인터넷 없이 실습하려면 원래 `docs` 폴더를 그대로 두세요.
RC2 파일에서 만든 PDF라면 공유 전에 링크를 확인하거나 [최신 안내서](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko)에서 다시 인쇄하세요.

`gitduet`으로 검색하고 첫 결과를 열어 보세요. [브랜치 삭제 사례](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#gitduet-KO)에서 각 방식이 무엇을 보존했는지, 언제 중단하고 어떤 대안을 고려할지 확인할 수 있습니다. 12개 사례와 공통 문서, 예시를 모두 한국어와 영어로 제공합니다.

도구 이름을 모르면 `주문 복원`, `쓰기 전환`, `ClickHouse 319`처럼 증상이나 오류 번호를 검색하세요. 단어의 순서를 바꿔도 됩니다. Enter는 첫 결과를 열고 Esc는 검색어를 지웁니다. 명령 옵션·지표 이름·버전은 문서에 나오는 그대로 입력하세요. 검색은 브라우저 안에서 동작합니다.

긴 질문에는 엔진 이름과 증상을 함께 넣으세요. `SQLite integrity_check 결과 ok`로 검색한 뒤 SQLite 사례를 열면 복원 시점에 따라 달라지는 주문 번호를 볼 수 있습니다. **관련 문서**로 표시되면 검색어의 일부만 일치한 것입니다. 예제를 실행하기 전에 발췌문을 읽고 본문에서 엔진, 버전, 중단 조건을 확인하세요.

**어느 파일을 받을까요?** [RC2 ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)에는 검색 안내서와 실습 여섯 개가 들어 있습니다. 전체 압축을 풀고 `duet-lab/docs/` 폴더를 그대로 둔 채 `START.html`을 여세요. RC1에서는 안내서를 따로 저장하세요. 브라우저 실습은 기록과 예시를 사용하며 실제 서비스에 접속하지 않습니다.

[43번도 돌아올까요?](https://fjvbn2003.github.io/duet-lab/backup.html?lang=ko)는 RC2에 포함되지 않습니다. 사이트에서 **파일로 저장**을 누르면 두 언어의 그림과 영상, 자막까지 `Duet-43.html` 하나에 담깁니다. 새 `main` 묶음에서는 `START.html`의 **서버 없이 주문 2건 복원하기**에서 그림을 먼저 열 수 있습니다.

[교대 수첩](https://fjvbn2003.github.io/duet-lab/shift.html?lang=ko)은 RC2 이후에 만든 실습입니다. 브라우저에서 **이 수첩 저장**을 누르면 HTML 파일 하나로 읽을 수 있습니다. `main`에서 만든 설치 묶음에서는 `START.html`의 **교대 수첩과 인쇄용 해설**을 선택하세요.

수첩의 그림은 [설치 시험](../examples/upgrade-rc2.json), [프록시 시험](../examples/approved_route/observed.json), [이름으로 연결한 파일 전송 시험](../examples/weedduet/partition-rejoin.json), [영수증 예제](../examples/acknowledgements.py)에서 왔습니다. [두 언어의 설명](shift/scenes.py)을 수정할 때는 [그림에 쓰는 값](shift/evidence.py)도 대조하세요. 실측값이 달라졌다면 설명을 검토하고 원본을 남겨 주세요.

## B에서 읽은 파일 번호 확인하기

[두 가지 중단 방법 비교](https://fjvbn2003.github.io/duet-lab/scans.html?lang=ko)는 RC2 공개 뒤 추가했습니다. **오프라인 저장**을 누르거나 새로 만든 묶음의 `START.html`에서 **A에서 보낸 파일 12개**를 여세요. **인쇄**하면 문제와 해설이 한 장씩 나옵니다.

[실험 20건의 기록](../examples/seaweed-operations.json)에서 첫 조회와 재조회를 따로 확인하세요. Rocky Linux 두 대에서 A를 일찍 강제 종료했을 때 동기화를 멈춘 쪽은 2개, 통신을 차단한 쪽은 12개였습니다. 파일 100개 실험과는 전송 방향이 반대입니다. 다시 시험한 결과가 다르면 이전 기록을 보존하고 새 기록을 별도로 남겨 주세요. [실습 원본](scans)을 바꾸기 전에 두 언어의 설명과 인쇄용 해설도 함께 대조합니다.

다시 빌드한 뒤 `node --test tests/browser/scans.test.cjs`를 실행하세요. 파일 번호를 하나씩 비교하며 인터넷 연결 없이 키보드로도 실습할 수 있는지 확인합니다.

## PR로 수정 제안하기

1. [포크](../BRANCHING.md)의 최신 `main`에서 작업용 브랜치를 만드세요. Wiki 저장소에 쓸 권한은 필요 없습니다.
2. [Markdown 원본](../wiki/)에서 영어 페이지와 `-KO` 한국어 페이지를 같이 고칩니다. 새 페이지는 두 언어 모두 `Home.md`와 `_Sidebar.md`에 연결하고 이전·다음 링크를 확인하세요. 첫 줄의 이동 링크와 빈 줄 다음에 `##` 제목을 두고 `###` 소제목, 구분선 아래의 이동 링크 순으로 구성합니다.
3. 코드 블록에는 `sh` 또는 `text`를 지정합니다. 두 언어의 셸 명령은 언어 옵션을 제외하고 동일해야 합니다. 링크에는 전체 HTTPS 주소를 사용합니다. 인증 정보, 실제 호스트 이름과 운영 기록은 넣지 마세요.
4. `docs/guide.html`을 다시 만들어 원본과 함께 PR에 넣습니다. 브라우저 예시와 바꾼 명령을 격리된 환경의 합성 데이터로 시험하고 **실패했을 때** 보이는 결과까지 적어 주세요.

도구별 Wiki는 [`handbook/projects/<도구명>.md`](projects/)에서 고치세요. [Git 사례](projects/gitduet.md)를 예로 삼아 `##` 제목에 실제 증상이나 결과를 적고, 재현할 수 있는 관찰 한 가지, 중단 조건, 대안과 근거 링크를 적습니다. 영어판과 한국어판 순서로 쓰고 사이에 구분선을 넣습니다. 두 언어판에서 해당 도구, 언어, 도입 실습으로 연결되는지 확인하세요. 실행 명령은 검증한 사용법 문서로 연결합니다.

기본 검사는 Python 3.9 이상에서 패키지 설치 없이 동작합니다. 안내서를 다시 만들 때는 Python 3.12와 인터넷 연결이 필요합니다. 저장소 루트에서 POSIX 셸로 아래 명령을 실행하세요.

```sh
envdir="$(mktemp -d)"
python3.12 -m venv "$envdir/guide"
py="$envdir/guide/bin/python"
"$py" -I -m pip install --require-hashes --only-binary=:all: --no-deps -r handbook/requirements.txt
"$py" -B -m handbook.build --write
"$py" -B -m handbook.build
python3 -B -m handbook.sources
python3 -B -m unittest discover -s tests -p test_wiki.py
python3 -B -m unittest discover -s tests -p test_project_guides.py
git diff --check
```

변경 내용을 검토하세요. 임시 폴더의 가상 환경은 작업 후 지워도 됩니다. 원본 검사는 목차, 셸 예시, 페이지 연결, Wiki 해시와 내장 파일을 확인합니다. CI에서는 파일을 처음부터 다시 만들고 [Chrome 오프라인 검사](../tests/browser/pages.test.cjs)도 진행합니다. 설명이 정확한지, 실제 복원이 되는지는 직접 확인해야 합니다.

검색이 어렵다면 사용자가 실제로 쓸 질문을 두 언어로 적어 보세요. [검색 코드](handbook.js)의 `questions`에는 해당 문서에서 답을 찾을 수 있는 질문만 넣습니다. 검색 결과에 그대로 표시될 수 있습니다. [브라우저 테스트](../tests/browser/pages.test.cjs)에는 질문을 다른 표현으로 입력하고 Enter로 연 문서가 기대한 답을 주는지 확인하는 예시를 추가하세요. 실제 주소·계정·주문 정보는 예시에서 빼세요.

## 오프라인에서 깨지는 페이지 찾기

파일을 더블클릭하면 잘 보이는데 웹에 올린 뒤에만 오류가 날 때가 있습니다.
예를 들어 Firefox가 사이트 루트에서 탭 아이콘을 찾으려다 차단될 수 있습니다.
각 HTML에 같은 아이콘을 넣고, 실행할 스크립트와 스타일은 본문 데이터를 넣기 전에 해시를 계산합니다.
스타일이나 스크립트를 고쳤다면 원본에서 페이지를 다시 만드세요.

첫 검사는 각 페이지의 해시와 아이콘을 대조합니다. 두 번째 검사는 임시 로컬 서버에서
페이지를 하나씩 열어 다른 파일을 요청하거나 콘솔에 오류가 남으면 실패합니다.
Node.js 20 이상과 Chrome이 필요합니다. 브라우저 의존성 설치 방법은 아래 실습과 같습니다.

```sh
python3 -B -m unittest discover -s tests -p test_page_icon.py
node --test tests/browser/site.test.cjs
```

## 마지막 응답 다음 번호를 확인하기

[실험 2](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko)의 앱 기록은 168번까지입니다. **B 조회**에서 센 범위도 1번부터 168번까지입니다.
**양쪽 대조**로 넘어가면 169번이 한 행씩 나옵니다. 169번을 두 번 요청했다는 뜻으로 읽히지 않게 두 서버의 값을 따로 표시합니다.

- [측정값](reply.json)은 `clients.lock.json`의 `mariaduet` 커밋에서 `test/results/ubuntu/client-reply.json`을 그대로 복사합니다.
  한 실험의 값이 달라지면 [두 언어의 설명](reply.py), Wiki, README, 그림도 대조하세요. 파일의 마지막 줄만으로는 요청이 어디까지 처리됐는지 알 수 없습니다.
- `python -m handbook.build --write`로 다시 만든 뒤 `node tests/browser/reply-preview.cjs`로 두 그림을 갱신하세요.
  `node --test tests/browser/reply.test.cjs`는 조회 범위, 파일로 저장한 뒤의 이동, 작은 화면과 인쇄를 검사합니다.
- [실험 3](https://fjvbn2003.github.io/duet-lab/reply.html?lang=ko&trial=3&step=2)에서 인쇄해 보세요. 어느 단계에서 인쇄해도 세 조회가 한 장에 있어야 합니다.
  세 번의 시간은 각각 한 VM에서 얻은 관측값입니다. 복구 시한으로 사용하지 마세요.

## 영수증 실습에서 한 줄이 빠졌다면

[거래 내역](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=ko)에서 먼저 A와 B의 차이 두 건을 찾으세요. **영수증 겹쳐 보기**를 누르면 `r-003`이 생겨야 합니다. 이 상태에서 주소를 복사해 새 탭에 붙여 넣어도 3번이 보입니다.

[예제](../examples/acknowledgements.py)의 `incident()`가 두 장부와 고객 영수증을 만듭니다. [페이지 생성기](receipts.py)는 실제 대조 코드로 세 줄을 뽑습니다. 표가 예제와 다르면 HTML을 직접 고치기 전에 아래 명령의 첫 출력에서 `r-003`을 찾으세요. `missing`이 두 번이고 마지막 열은 `equal`입니다.

두 언어의 문장과 [인쇄용 그림](../docs/receipts.ko.svg)을 함께 고치려면 [생성기](receipts.py)를 편집한 다음 아래처럼 다시 만드세요. 위에서 준비한 파이썬 가상 환경과 브라우저 의존성을 씁니다.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m handbook.build --write
python3 -B -m unittest discover -s tests -p test_receipts.py
node --test tests/browser/receipts.test.cjs
```

## 주문 2번에서 3번까지의 기록 수정하기

[넷째 장면](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4)에서 A는 앱 계정의 쓰기를 허용합니다. 프록시는 연결을 끊습니다. 그림을 바꿀 때는 두 상태를 따로 읽을 수 있는지 확인하세요. 주문 3번의 성공 응답은 B에서 옵니다. A에서 다시 읽기 전까지는 확인 전으로 표시합니다.

- 문구와 그림은 [route.py](route.py), 동작은 [route.js](route.js), 화면과 인쇄 규칙은 [route.css](route.css)에서 수정합니다. `docs/route.html`은 위의 빌드 명령으로 다시 만듭니다.
- [재현 코드](../examples/approved_route/README.ko.md)를 바꿨다면 격리된 환경에서 두 버전을 모두 실행하세요. `--report`로 생성한 두 파일과 [기존 기록](../examples/approved_route/observed.json)을 대조합니다. 달라진 값과 이유를 PR에 적어 주세요. 기존 기록에서 해시만 고치면 실험 결과를 확인할 수 없습니다.
- 그림이 달라졌다면 브라우저 의존성을 설치한 뒤 `node tests/browser/route-preview.cjs`로 한·영 미리보기를 다시 만듭니다. 저장한 HTML 한 파일과 압축을 푼 안내서에서 각각 링크를 열고, A4 첫 장에 1~4번, 뒷장에 5~8번이 나오는지 봅니다.

아래쪽 [권한 회수 실습](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#drain-ko)은 별도 DB 두 대의 기록입니다.
[두 버전에서 예제를 실행](../examples/approved_route/README.ko.md#권한-회수-뒤에-커밋하기)한 뒤
`handbook.drain`으로 [조회 기록](../examples/approved_route/drain.json)과 비교하세요.
그림의 주문 번호에는 새 연결에서 보인 값만 씁니다. 처음 입력한 연결이 보는 값은 다릅니다.

[준비된 거래 그림](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko)에서 확정과 취소는
서로 다른 시험입니다. [두 버전에서 각각 재현](../examples/approved_route/README.ko.md#앱-연결-없이-남은-거래)하고
`handbook.prepared`로 [기록](../examples/approved_route/prepared.json)과 비교하세요.
[표와 설명](prepared.py)이나 [움직임](prepared.css)을 수정하면 키보드만으로 세 상태를 차례로 확인하세요.
애니메이션을 꺼도 두 결과의 주문 번호가 달라야 합니다.
한 결과를 고르고 주소를 새 창에서 열어 보세요. 언어를 바꿔도 같은 주문 번호가 남아야 합니다.
**세 결과를 한 장에 인쇄**로 결정 전, 확정, 취소가 한 장에 나오는지 확인하세요.
기본 인쇄에는 기존 여덟 장면이 두 쪽에 걸쳐 나옵니다.

```sh
python3 -B -m unittest discover -s tests -p 'test_*route.py'
python3 -B -m unittest discover -s tests -p 'test_drain*.py'
python3 -B -m unittest discover -s tests -p 'test_prepared*.py'
npm --prefix tests/browser test
```

PR에서는 기록과 화면을 검사합니다. `main`에서는 HAProxy로 다섯 도구의 두 방향을 모의 시험하고 실제 PostgreSQL 한 쌍으로 16.16과 19.0을 차례로 시험합니다. 결과가 그림과 달라지면 오프라인 배포 묶음을 만들기 전에 멈춥니다.

## 두 장부에서 주문 2번 확인하기

[MariaDB 실습](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)에서 **확정한 기록**을 열고
PostgreSQL로 건너가세요. **취소한 경우**를 고르고 다시 MariaDB로 돌아오면
두 서버에 1번만 있어야 합니다. 두 엔진의 결정 전 건수는 달라도 됩니다.
시험에서 MariaDB는 각각 한 건, PostgreSQL은 A에만 한 건을 보고했습니다.

[첫 장면](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko&scene=1)에서 **재생**을 누르세요.
위쪽 시계는 서버에서 값을 읽은 시각입니다. 아래 막대는 설명을 재생한 시간입니다.
17초에 두 번째 실험을 새로 시작하고 [28초에 두 결과를 나란히 놓습니다](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko&scene=6).
막대를 움직이거나 언어를 바꾸면 재생이 멈춥니다. 닫은 뒤 원래 선택한 기록이 남아 있는지 확인하세요.

- 장면을 고칠 때는 [여섯 장면의 문구](xa_film.py)와 [가로 화면 배치](xa_film.css)를 확인하세요.
  표의 값과 시각은 측정 기록에서 읽습니다. 서버의 대기 건수를 합치거나 취소한 거래를 나중에 확정한 것처럼 이어 붙이지 마세요.
- 문구는 [xa.py](xa.py)에서 두 언어를 함께 고칩니다. [측정 기록](xa.json)은 MariaDB의
  `test/results/ubuntu/prepared-xa.json`과 바이트 단위로 같아야 합니다. 식별자는 넣지 마세요.
- 그림이 바뀌면 아래 순서로 두 언어의 미리보기를 만드세요.
  첫 줄은 위키 빌드용 가상 환경에서 실행합니다. 브라우저 의존성도 위에서 설치한 것을 씁니다.
- 화면에서 **이 페이지 저장**으로 받은 파일과 설치 ZIP의 `START.html`을 각각 열어 보세요.
  한 파일만 저장하면 다른 실습은 공개 사이트에서 열립니다. ZIP에서는 인터넷을 끊고도 두 실습을 오갈 수 있습니다.

```sh
python3 -B -m handbook.build --write
node tests/browser/xa-preview.cjs
python3 -B -m unittest discover -s tests -p 'test_xa*.py'
node --test tests/browser/xa.test.cjs tests/browser/route.test.cjs
```

## 네 장면으로 구성된 복구 실습 수정하기

[주문 43번](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1)에서 **재생**을 누르고 화면이 멈추면 두 사본을 비교합니다. [두 사람이 연습하는 방법](../wiki/Visual-drills-KO.md)에서 실습 목표를 확인하세요. 현재 웹사이트와 새로 만든 묶음에는 그림이 포함됩니다. 이미 배포한 RC2에는 당시 안내서가 들어 있습니다.

1. [도구별 원본](projects/)에서 커밋이 고정된 실험을 먼저 읽습니다. 비교하는 두 값이 같은 시점과 단위, 같은 사본을 가리키는지 확인하세요. 노드 수, 성공 응답 수와 리비전은 서로 다른 값입니다. 별도의 대조 실험이나 줄여 쓴 다이제스트는 본문에서 구분합니다.
2. [flows.json](flows.json)의 두 언어를 함께 수정합니다. 언어별 배열은 A와 B의 이름, 질문, 두 선택지, 해설 순서입니다. `correct`는 0부터 시작하는 선택지 번호입니다. `frames`의 각 항목에는 양쪽 값과 상태, 언어별 제목·설명·그림 문구가 있습니다. 세 번째 장면에서 판단합니다. 마지막 장면에도 복구가 보류될 수 있습니다.
3. 숫자나 방향을 바꾸기 전에 [근거와 연결하는 코드](flow.py)를 원래 기록과 대조하세요. 설명을 위해 중간 상태를 그렸다면 검토자에게 알려 주세요. 전송 방향, 중단 조건, 로컬 예제와 실제 배포의 차이를 보존하고 위 명령으로 다시 빌드합니다.
4. Python과 Node.js 20 이상, Chrome으로 아래 검사를 실행합니다. 네트워크를 끄고 파일을 열어 세 번째 장면에서 언어를 바꾼 뒤 두 언어를 각각 인쇄하세요. A4 한 장에 그림 한 개, 관측 기록 네 개, 판단 근거가 들어가는지 확인합니다. 동작 줄이기를 켜고 방향키로 조작해 보세요. 스크립트를 꺼도 본문이 보여야 합니다.

```sh
python3 -B -m unittest discover -s tests -p test_flow.py
python3 -B -m unittest discover -s tests -p test_project_art.py
npm --prefix tests/browser ci --ignore-scripts --no-audit --no-fund
npm --prefix tests/browser test
```

빌드하면 [단일 파일 실습](../docs/flow.html), 같은 그림을 포함한 검색 안내서, [도구별 한·영 그림](../docs/diagrams/)이 만들어집니다. 생성 파일과 원본은 같은 PR에 포함하세요. 그림 변경은 각 프로젝트에 별도 PR로 반영할 수 있습니다. `<tool>.svg`와 `<tool>.ko.svg`를 해당 저장소의 `docs/recovery.svg`와 `docs/recovery.ko.svg`로 각각 복사합니다. README에는 그림을 설명하는 대체 텍스트와 첫 장면으로 가는 일반 링크를 유지합니다. `../projects/` 아래에 12개 저장소가 있으면 다음 명령으로 수정하거나 게시하지 않고 사본과 링크를 검사할 수 있습니다.

```sh
python3 -B -m handbook.project_art ../projects
```

### 방향키로 선택지를 옮겨 보기

한·영 실습에서 Tab으로 선택지에 들어간 뒤 오른쪽과 왼쪽 방향키를 눌러 보세요. 선택한 답을 가리키는 색과 키보드가 머무는 곳을 가리키는 테두리가 모두 움직여야 합니다. WebKit에서는 방향키로 이동한 라디오 버튼이 `:focus-visible`과 일치하지 않을 수 있습니다. 입력 요소를 작게 숨긴 화면에서는 `input:focus`에 맞춰 옆의 보이는 라벨에 테두리를 그립니다.

기본 브라우저 시험은 Chrome을 사용합니다. 같은 버전의 Playwright용 브라우저를 따로 설치한 환경이라면 저장소 최상위에서 아래 명령으로도 확인할 수 있습니다.

```sh
DUET_FOCUS_BROWSER=webkit node --test tests/browser/radio.test.cjs
DUET_FOCUS_BROWSER=firefox node --test tests/browser/radio.test.cjs
```

### SQLite 전송 중단 장면을 수정할 때

[두 파일 그림](../docs/interrupted.ko.svg)과 [영상 대본](../docs/clips/backup.ko.md)은 같은 [관측값](../examples/sqlite-stop.json)을 씁니다. 코드에서 임의로 파일을 만들지 말고 [실험](../wiki/SQLite-transfer-KO.md)을 먼저 재현하세요. 버전 문자열이 같은 두 설치본은 실행 파일의 SHA-256으로 구분합니다.

1. 같은 신호를 세 시점에 따로 보냅니다. DB만 저장된 경우와 두 파일 모두 저장된 경우의 주문은 같고, 복원 결과는 달라야 합니다. 다르면 원인을 확인하기 전까지 그림과 영상을 그대로 두세요.
2. [그림 코드](interrupted.py)를 고치고 두 언어의 그림을 다시 만듭니다. `copy.db`는 실습에서 쓴 이름이고 영상에서는 실험 파일명 `B.db`를 씁니다. 그림은 키보드로 넘겨 보고 인쇄할 때는 세 장면이 모두 나오는지 확인하세요.
3. 영상이 달라졌다면 `docs/clips/backup.{ko,en}`의 MP4, WebVTT 자막, Markdown 대본을 함께 검토하세요. 00:12에는 `receipt_invalid`, 00:19에는 복원 성공이 나옵니다. 00:27부터 세 결과가 한 화면에 보입니다. 한 파일로 저장한 안내서는 영상을 포함하지 않습니다.
4. 검토를 마친 뒤에만 [파일 해시](interrupted.json)를 갱신합니다. `python3 -B -m unittest discover -s tests -p test_sqlite_stop.py`로 그림, 시간, 자막과 해시를 대조하세요.

### `reconcile`이 읽은 B 파일 확인하기

[전표 두 장](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=ko)으로 마감본과 복원본을 비교합니다.
[네 번의 실행 기록](../examples/order-43.json)에서 인수 순서를 유지하세요.
현재 동작은 Lab 루트에서 `python3 -B examples/order_43.py`로 백업을 새로 만들어 확인합니다.
RC 열은 당시 실행 결과입니다. [화면](order_43.py), 스타일이나 스크립트를 고친 뒤 안내서를
다시 만들고 `python3 -B -m unittest discover -s tests -p test_order_43.py`로 시험하세요.
Tab으로 **순서 바꾸기**에 가서 Enter를 누릅니다. RC에서는 종료 코드가 달라지고
`0dbd058`에서는 두 파일 모두 읽지 않습니다. 인쇄하면 네 줄과 교대 기록란이 한 장에 나와야 합니다.
제목이나 전표를 바꾸면 `node tests/browser/order-preview.cjs`로
[공유용 그림](../docs/order-43.png)을 다시 만드세요. 복원본에만 43번이 빠져야 합니다.

### 주문 43번 문제를 고칠 때

[사본 세 개](../docs/backup.html) 중 01은 [두 VM에서 복원한 기록](../examples/upgrade-rc2.json)의 첫 번째 결과입니다. 02와 03은 [서로 다른 중단 시험](../examples/sqlite-stop.json)의 마지막 두 결과입니다. 02에 검증 기록을 따로 붙여 03을 만들면 시험의 의미가 달라집니다.

1. 설명과 그림은 [backup](backup/)에서 고치세요. 주문 번호와 답은 `compare()`가 기록에서 읽습니다. 영상이나 자막을 바꾸면 위의 파일 해시도 확인하세요.
2. `python3 -B -m handbook.build --write`로 다시 만들고 `python3 -B -m unittest discover -s tests -p test_backup.py`로 검사하세요.
3. `docs/backup.html` 하나만 빈 폴더로 옮겨 인터넷을 끄고 열어 보세요. 02에서 두 주문을 고르면 복원을 거부한 이유가 나와야 합니다. 15초에 멈춘 채 언어를 바꿔 보세요. 22초에는 검증 기록이 보입니다.
4. 그림이나 제목을 바꾸면 `node tests/browser/backup-preview.cjs`로 [공유용 그림](../docs/backup.png)을 다시 만들고 확인하세요.
5. 두 언어로 각각 인쇄 미리보기를 여세요. 첫 장에 문제와 빈칸 세 쌍, 둘째 장에 답과 출처가 나옵니다. 자바스크립트를 끄면 두 언어가 이어집니다.

세 파일 모두 `sqliteduet 0.2.0`을 출력합니다. `examples/sqlite_stop.py`는 검토한 실행 파일의 해시만 허용합니다. `sqlite-stop.json`의 `clients[].result`가 어떤 기록을 읽을지 정합니다. `stops`는 RC2 영상과 실습 묶음, `cleaned`는 [작업 폴더를 정리하는 변경](https://github.com/fjvbn2003/sqliteduet/commit/775bdcea53c5308727eef1804fd60824f0504bb0)입니다.

각 파일로 두 명령과 두 신호, 세 시점을 조합해 환경당 12번 시험했습니다. 다섯 환경에서 나온 주문 번호, 검증 기록, 종료 코드를 비교하세요. 정리 후에는 작업 폴더와 파일 이름 간의 연결만 달라졌습니다. 복원 결과가 다르면 이 설명과 문제의 답을 함께 다시 검토하세요.

**내 파일 확인**은 이름을 바꾼 파일로도 시험하세요. 크기가 같은 다른 파일에는 일치한다고 표시하면 안 됩니다. 입력한 파일이나 파일명을 저장하지 마세요. 브라우저에서 해시 계산을 지원하지 않을 때에도 명령과 해시 목록을 볼 수 있어야 합니다.

### 짧은 애니메이션 내보내기

이용자가 GIF를 열면 한 번 재생하고 멈춥니다. 각 도구의 Wiki와 README에는 기본 화면이 움직이지 않게 SVG 그림에 실습 링크를 넣습니다. Wiki에는 해당 도구의 그림 주소와 첫 장면 주소를 정확히 적습니다. 내려받은 검색 안내서에는 SVG가 들어 있습니다.

장면이 달라지면 같은 브라우저 환경과 명령줄에서 사용할 수 있는 FFmpeg로 [렌더링 도구](../tests/browser/story.cjs)를 실행합니다. 네트워크를 끈 상태로 로컬 페이지를 열어 GIF와 공유용 미리보기, 파일 목록을 새 폴더에 저장합니다. 저장소 루트에서 실행하세요.

```sh
scratch="$(mktemp -d)"
node tests/browser/story.cjs "$scratch/review"
```

변경된 GIF를 두 언어로 재생하고, 멈추는 시점과 모든 문구를 확인하세요. 새 폴더에서 검토한 GIF와 미리보기를 `docs/animations/`로 복사하고 해당 파일의 목록 항목을 `handbook/animations.json`에 반영합니다. 컴퓨터에 따라 글꼴과 그림의 해시가 달라질 수 있습니다. 바뀌지 않은 GIF와 해시는 그대로 둡니다. `python3 -B -m unittest discover -s tests -p test_animation.py`로 장면 원본과 출력 파일을 각각 검사합니다.

## 사례와 미리보기 수정하기

[사례 모음](https://fjvbn2003.github.io/duet-lab/cases/ko/)은 스크립트를 꺼도 읽을 수 있습니다. 예를 들어 [Git 사례](https://fjvbn2003.github.io/duet-lab/cases/ko/gitduet.html)는 브랜치 하나를 지운 뒤 두 보관 방식이 무엇을 남겼는지 보여 줍니다. 사례를 공유할 때는 해당 언어의 주소를 복사하세요. 안내서 전체를 저장할 때는 **오프라인 저장**을 사용합니다.

- 제목과 관찰 결과, 중단 조건은 [도구별 Wiki 원본](projects/)에서 고치세요. 제목, 시작 링크, 관찰 결과, **중단할 때**, 선택 기준, 근거 링크, 참여 링크 순으로 빈 줄을 둡니다. 영어판의 중단 문구는 **When to stop**입니다. 근거의 첫 링크는 해당 실험을 기록한 전체 커밋 ID로 고정합니다.
- [비교 그림의 두 값](observations.json)은 같은 실험에서 가져오고 단위와 읽은 시점을 적습니다. 언어별 숫자를 대조합니다. 두 값이 서로 다른 실험에서 나왔다면 한 그림에 넣지 마세요. SQLite의 주문 번호 42·43은 첫 복원 실습에서 확인합니다.
- [기존 방식과 장단점](../duet_lab/alternatives.json)은 비교표와 함께 갱신합니다. 근거 링크의 측정 조건, 두 노드에서 실제로 본 결과와 실패 후 중단할 작업을 검토자가 재현할 수 있어야 합니다.

두 번째 그림은 [Ubuntu 실측 기록](fieldnotes.json)을 씁니다. 예를 들어 주문 42번과 43번을 비교한 첫 복원 실습과, 쓰기를 계속하며 1,505행을 복원한 실험은 별개입니다. [파일별 해시](../clients.lock.json)에서 해당 도구의 `reports`를 찾아 `report`와 `report_sha256`에 맞는 JSON을 여세요. 시험 기록이 바뀌면 기존 그림의 숫자, 단위, 검사 순서와 두 언어의 문장을 새 결과에 맞춰 검토한 뒤 해시를 갱신하세요. 그림의 행 순서는 두 언어에서 같아야 합니다. NATS의 네 번째 메시지처럼 실험 코드에만 값이 있는 경우 해당 커밋의 코드도 연결합니다.

SeaweedFS에는 뒤에 따로 진행한 두 시험이 있습니다. [한 VM의 누락 기록](../examples/weedduet/partition-rejoin.json)은 빠진 경로와 이름 조회 오류를 비교합니다. [두 VM의 대조 기록](../examples/weedduet/partition-pair.json)은 별도로 보관한 사본 한 바이트만 바꾼 시험입니다. 두 JSON은 [그림 원본](fieldnotes.py)의 `WEED_RESULTS`가 가리키는 커밋에서 가져옵니다. 같은 파일을 다시 내려받아 해시를 확인한 뒤에만 바꾸세요. 새 시험의 결과로 과거의 누락 기록을 덮어쓰지 마세요.

위 빌드가 `docs/guide.html`, `docs/cases/`의 한국어·영어 HTML과 `docs/sitemap.xml`을 만듭니다. 빌드한 뒤 다음 명령으로 사례를 검사하세요. 본문만 고쳤다면 미리보기는 그대로 써도 됩니다.

```sh
python3 -B -m unittest discover -s tests -p test_case_pages.py
python3 -B -m unittest discover -s tests -p test_ubuntu_cases.py
```

제목, 두 값, 스타일 등 미리보기에 보이는 부분을 바꿨다면 Node.js 20 이상과 Chrome이 설치된 일회용 작업 폴더에서 아래 명령을 실행하세요. Chrome 실행 파일을 직접 지정할 때는 `CHROME_BIN`을 사용합니다. 한글이 깨지거나 잘리지 않았는지 1280×640 PNG를 열어 확인합니다.

```sh
npm --prefix tests/browser ci --ignore-scripts --no-fund --no-audit
node tests/browser/previews.cjs
python3 -B -m unittest discover -s tests -p test_case_pages.py
npm --prefix tests/browser test
```

`handbook/previews.json`과 변경된 원본, HTML, PNG, 사이트맵을 함께 검토하세요. 화면 검사는 잘못된 숫자나 업무에 맞는 복구 기준을 판단할 수 없습니다.

### 같은 키를 두 번 쓴 실험을 수정할 때

[두 행의 시각](clock_order.json)은 [서버 두 대에서 같은 키를 받은 실험](../docs/validation.ko.md#pgduet-pair)의 일부입니다.
[초기 데이터와 결제 표를 확인한 기록](../examples/pgduet-pair.json)과는 별개입니다. 두 서버에 쓰는 실험은 버려도 되는 전용 환경에서만 하세요.

1. 첫 응답과 다음 요청 사이의 시간은 클라이언트 하나의 단조 시계로 잽니다. 행 시각 차이는 B에서 A를 뺍니다. 둘 다 마이크로초 단위로 기록하세요.
2. 최종값은 각 서버에서 직접 읽습니다. 시각으로 추정한 값을 넣지 마세요. 양쪽 충돌 기록에 남은 값과 처리 결과를 확인합니다. 공개할 때는 시험용 값만 남깁니다.
3. [그림 생성 코드](clock_order.py)의 검사를 통과하더라도 원본과 대조한 뒤 기록의 해시를 갱신합니다. 입력 파일을 키 순으로 정렬한 공백 없는 JSON의 SHA-256을 사용합니다. [회귀 시험](../tests/test_clock_order.py)과 한·영 설명도 같이 검토하세요.
4. 네트워크를 끄고 운영 안내에서 52번을 엽니다. 방향키로 53번을 골라 두 서버에서 읽은 값과 빠진 값이 서로 바뀌는지 확인하세요. 53번을 선택한 채 인쇄해도 52번과 53번이 한 장에 함께 나와야 합니다.

### 영수증 43번의 검증 기록을 수정할 때

1. [시험 조건](../docs/validation.ko.md#receipt-inventory)을 확인하세요. 그림에는 주문을 미리 넣은 경우만 씁니다. 두 DB의 실제 테이블과 `pgduet.managed` 목록을 **각각** 읽으세요. 미등록 테이블과 빈 테이블을 구분합니다.
2. [검사 기록](receipt_inventory.json)을 바꾸기 전에 버전 두 가지와 초기화 방식 두 가지를 조합한 네 건을 다시 확인하세요. 세 명령의 종료 코드와 출력에서 이름을 읽고 양쪽 하트비트 행을 전후로 대조합니다. 데이터는 합성 값만 사용하세요.
3. 원본과 검토한 뒤 [생성 코드](receipt_inventory.py)에서 정렬한 공백 없는 JSON의 SHA-256을 갱신합니다. [회귀 시험](../tests/test_receipt_inventory.py)을 실행하고 키보드로 세 검사를 바꿔 보세요. 영수증 위치는 움직이지 않습니다. 인쇄하면 세 결과가 모두 보입니다.

### etcd의 용량 경보와 주문 43번

1. [측정값](etcd_space.json)의 클라이언트 해시를 [RC2 목록](../examples/rc2/clients.lock.json)과 비교하세요. 실행 파일만 같아도 컨테이너, 인증서, 호스트 구성은 다를 수 있습니다.
2. [시험 조건](../docs/validation.ko.md#etcd-space)을 읽고 경보를 낸 멤버와 양쪽에서 읽은 마지막 값을 확인합니다. 처음 읽은 리비전, 확인용 쓰기 후의 리비전, 43·44·45번의 두 조회 결과를 모두 보존하세요.
3. 기록을 바꾸면 [생성 코드](etcd_space.py)와 [시험](../tests/test_etcd_space.py)도 맞춰 봅니다. 두 막대가 같은 눈금을 쓰는지, B의 파일 크기와 사용량이 구별되는지 확인하세요. 자바스크립트를 끈 채 ZIP의 시작 화면에서 열고 키보드로 단계를 바꿔 보세요. 인쇄하면 세 단계가 모두 보여야 합니다.

### 208번 주문과 첫 승인 금액

1. [Valkey](../docs/cases/ko/valkeyduet.html#replica-window)에서 네 조건을 바꿔 보세요. `f8`의 208번은 A의 사본에만 남고, 209번은 어느 쪽에도 없습니다. `w8`은 다른 회차입니다. `acknowledged`가 `null`이면 `WAIT`을 실행하지 않았습니다.
2. [Git](../docs/cases/ko/gitduet.html#saved-refs)에서 기본 번들만 고르세요. 현재 금액 900은 보이고 이전 금액은 빈칸이어야 합니다. [실습](../docs/validation.ko.md#saved-refs)에는 묶음과 다른 버전이 필요합니다.
3. 기록의 출처는 [Valkey](../examples/valkey-receipts.json)와 [Git](../examples/git-kept.json)입니다. 기록을 갱신할 때는 원본을 대조한 뒤 [생성기](recovery_records.py)의 체크섬, 양쪽 언어의 설명과 [검사](../tests/test_recovery_records.py)를 같이 검토하세요. 페이지와 인쇄 미리보기에서 수치가 같은지 확인하세요.

### 청구서와 빈 마감 파일

1. [두 VM의 기록](../examples/s3-invoice.json)을 [도구 쪽 원본](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2/tests/ubuntu)과 대조합니다. 기록을 바꾸면 [생성기](recovery_records.py)의 지문과 [검사](../tests/test_recovery_records.py)를 함께 검토하세요.
2. [로컬 재현](../docs/validation.ko.md#saved-invoice) 후 ZIP에서 자바스크립트를 끄고 [다섯 장면](../docs/cases/ko/s3duet.html#saved-invoice)을 방향키로 바꿔 보세요. 3번과 5번은 양쪽이 일치해도 승인본과 다릅니다. 인쇄본에는 다섯 장면 모두, 마지막 장면에는 객체 한 개와 28바이트가 보여야 합니다.

## 복구 훈련표 점검하기

[훈련표](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=ko)는
[한국어](../wiki/Pilot-KO.md)와 [영어](../wiki/Pilot.md) 문서의 표에서
각 도구의 장애 시나리오와 보류 조건을 읽습니다. 양쪽에 모든 도구를 넣고
표 안에는 일반 텍스트만 사용하세요. 위 환경에서 `python -m handbook.build --write`를
실행한 뒤 안내서와 `docs/pilot.html`의 변경을 함께 검토합니다.

업무별로 [복구 목표를 정하고](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_objective_defined_recovery.html)
[계획을 검증](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_dr_tested.html)하는 절차를 참고하세요.
누락 건수와 데이터 공백, 업무 중단 시간은 각각 측정합니다. 이전 시점의
백업은 복원이 아무리 빨라도 주문이 빠질 수 있습니다.

누락 허용량 0건에 누락 1건을 입력해 보세요. 시간 한도를 넘겨 보고
실측값을 지운 뒤 격리 여부를 미확인으로 두세요. 모두 확인해도 운영자의
검토가 필요합니다. 양쪽 언어, 인쇄본과 Markdown 저장을 점검합니다.
훈련표는 입력이 사실인지 알 수 없습니다. 실측 결과는 비공개로 보관하세요.

```sh
python3 -B -m unittest discover -s tests -p test_pilot.py
npm --prefix tests/browser test
```

## 좋은 문서의 기준

| 독자의 질문 | 문서에 담을 내용 |
| --- | --- |
| 우리 환경에서 쓸 수 있나요? | 시험한 버전과 사례, 피해야 할 조건과 검토할 대안 |
| 안전하게 따라 할 수 있나요? | 준비물, 시작 폴더, 권한, 네트워크, 예시 입력, 예상 출력, 변경 사항과 정리 방법 |
| 여기서 멈춰도 되나요? | 실패나 결과 불명 사례, 계속 막아 둘 동작, 보존할 증거와 재시도 방법 |
| 운영할 수 있나요? | 허용 손실과 중단 시간 검증, 독립적인 대조, 앱 확인과 롤백 훈련 |

문서의 효과를 보려면 처음 온 동료가 도움 없이 [도입 실습](../wiki/Pilot-KO.md)을 진행하도록 해 보세요. 준비 시간, 첫 복원 성공 시점, 도움이 필요했던 곳, 오래된 백업의 해석과 격리 여부가 불확실할 때의 판단을 기록합니다. 현장 기록은 내부에 보관하세요. [짧은 실습 후기](https://github.com/fjvbn2003/duet-lab/issues/new?template=tryout.yml)에는 공개 예시만 사용합니다. 자동 시험과 사람이 직접 성공한 결과는 따로 집계합니다.

### 참고한 프로젝트

[Litestream](https://litestream.io/getting-started/)은 준비물을 알려주고 다른 파일에 복원합니다. [restic](https://restic.readthedocs.io/en/stable/045_working_with_repos.html)은 기본 검사 범위와 데이터 전수 검사에 드는 시간·전송 비용을 구분합니다. [PostgreSQL](https://www.postgresql.org/docs/18/warm-standby-failover.html)은 전환 후 기존 쓰기 노드가 돌아올 상황을, [etcd](https://etcd.io/docs/v3.6/op-guide/recovery/)는 복원 후 캐시나 변경 구독을 쓰는 클라이언트를 다룹니다. 문서 작성과 검증에 참고하되 실제 복구는 해당 엔진과 구성에 맞는 절차를 따라야 합니다.

## 검토 후 공개하기

관리자는 검토한 페이지를 별도 [GitHub Wiki 저장소](https://docs.github.com/en/communities/documenting-your-project-with-wikis/about-wikis)에 반영합니다. Pages는 `docs/`의 안내서를 제공합니다. Wiki를 새로 복제하고 마지막으로 공개한 원본과 대조하세요. 직접 고친 내용이 있으면 PR을 통해 원본에 먼저 반영합니다. 이름 변경과 삭제를 포함해 변경된 Markdown을 확인한 뒤 아래 명령으로 수정한 Wiki 사본을 비교하세요. Lab 저장소 옆에 Wiki 사본이 있을 때 Lab 루트에서 실행합니다.

```sh
python3 -B -m handbook.sources --compare ../duet-lab.wiki
```

도구별 Wiki도 비교하려면 `https://github.com/fjvbn2003/<도구명>.wiki.git`을 각자 `../project-wikis/<도구명>/`에 새로 복제하세요. 아래 명령은 도구별 `Home.md`와 검토된 파일을 읽어서 대조합니다. 웹 편집기가 빠뜨린 마지막 줄바꿈 한 개는 허용합니다. 차이가 있으면 공개 전에 양쪽 기록을 검토하세요. 다른 Wiki 페이지는 그대로 둡니다.

```sh
python3 -B -m handbook.sources --compare-projects ../project-wikis
```

대조에 성공한 뒤 일반적인 빨리 감기 방식으로만 푸시합니다. 로그인하지 않은 상태로 공개 페이지와 언어 전환, 링크와 오프라인 다운로드를 다시 확인하세요. 외부 PR에는 게시 권한을 주지 마세요.

## 새 평가판을 연결할 때

공개 배포본을 다시 내려받아 출처를 확인한 뒤 [download.json](download.json)과
[배포 경로 검사](../tests/test_download.py)의 버전, 커밋, ZIP 크기와 SHA-256을 대조해 바꾸세요.
`python3 -m handbook.download /path/to/Duet-offline.zip`으로 실제 ZIP을 확인할 수 있습니다.
README와 Wiki, 설치·검증 문서의 명령을 두 언어로 실행하고 안내서를 다시 만드세요.
브라우저는 두 버전 중 하나와 크기가 맞을 때만 ZIP을 메모리로 읽습니다.
ZIP이 32 MiB를 넘는 경우에는 로컬 파일 검증 방식을 다시 검토하세요.
