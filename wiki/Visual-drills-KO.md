[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills)

## 그림으로 보는 복구 사례 12개

[첫 백업을 복원하는 장면](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=1)에서 **재생**을 누르면 세 번째 장면에서 멈춥니다. 원본에는 주문이 두 건인데, 복원한 파일에는 한 건뿐입니다. 파일 검사 결과는 `ok`입니다.

### 둘이서 교대 연습하기

A는 RC2이고 B에는 새 도구가 있습니다. 지금 막 B를 바꾼 걸까요, 방금 A를 되돌린 걸까요? [교대 수첩](https://fjvbn2003.github.io/duet-lab/shift.html?lang=ko)을 열어 다음 작업을 종이에 적은 뒤 **작업 일지 펼치기**를 누르세요. 두 사람이 다른 답을 골랐다면 일지의 어느 줄에서 갈렸는지 비교해 보세요.

이어서 주문 43번, 프록시를 거치지 않은 접속, 파일 28번과 결제 영수증을 살펴봅니다. 각 장면의 **시험 조건과 측정값**에서 당시 기록을 볼 수 있습니다. 수첩을 저장해 오프라인에서 열거나, 문제와 해설을 한 장씩 인쇄할 수 있습니다.

### 주문 43번이 빠진 이유

실습에서 실행한 조회문은 `SELECT id FROM orders ORDER BY id`입니다. 실험용 테이블에는 주문 번호만 들어 있습니다.

| 시점 | 원본 A | 복원본 B | 확인한 내용 |
| --- | --- | --- | --- |
| 첫 백업 후 43번 접수 | 42, 43 | 42 | 첫 백업을 뜬 시점에는 43번이 없었습니다. |
| 새 요청에 첫 백업 제출 | 42, 43 | 42 | 첫 백업의 요청 ID가 달라 검증을 통과하지 못했습니다. |
| 새 백업을 다른 경로에 복원 | 42, 43 | 42, 43 | 이번에는 주문 번호 두 개가 일치했습니다. |

파일이 정상이어도 복구할 시점보다 오래됐을 수 있습니다. 실제 서비스라면 주문 번호 외에 금액과 상태도 앱이 성공으로 기록한 내역과 대조하세요.

### 실험별로 달라진 값

아래 링크는 차이가 드러난 장면에서 열립니다. **1**을 누르면 처음부터, **결과 보기**를 누르면 마지막 기록을 볼 수 있습니다. GIF는 네 장면을 한 번에 재생합니다.

| 실험 | 상황 | 관찰 결과 |
| --- | --- | --- |
| [SQLite](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/sqliteduet.ko.gif) | 첫 백업 뒤에 43번 주문 접수 | 첫 복원은 42번, 두 번째 복원은 42번과 43번 |
| [PostgreSQL](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/pgduet.ko.gif) | A에 v2 커밋 | B에 바로 질의하면 v1 |
| [MariaDB](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.ko.gif) | SQL 스레드를 멈추고 쓰기 | 수신 확인은 2건, B에서 읽은 마지막 값은 v1 |
| [Valkey](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/valkeyduet.ko.gif) | A에서 SET 128건 성공 | A를 멈춘 뒤 B에서 찾은 키는 64개 |
| [ClickHouse](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/clickduet.ko.gif) | 2번 행 삽입 중 오류 319 | 재시도하기 전에 이미 A에 2번 행이 존재 |
| [etcd](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/etcdduet.ko.gif) | 복제를 끊고 2초 뒤 A 정지 | 성공한 487건 중 B에서 259건 확인 |
| [SeaweedFS](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/weedduet.ko.gif) | 파일 전송을 막았다가 재개 | 하트비트가 돌아왔지만 A에서 파일 28개 누락 |
| [Git](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/gitduet.ko.gif) | A에서 retired 삭제 | 미러는 양쪽에서 삭제, gitduet는 B에 보존 |
| [CouchDB](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/couchduet.ko.gif) | A에서 청구서 삭제 | 내장 복제는 양쪽에서 삭제, couchduet는 B에 보존 |
| [NATS JetStream](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/natsduet.ko.gif) | 기존 미러와 새 미러의 지연이 모두 0 | 2번 메시지는 기존 미러에만 존재 |
| [S3](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/s3duet.ko.gif) | 같은 키에 서로 다른 내용 | rclone은 다른 키를 복사, s3duet는 작업 전체 보류 |
| [OCI registry](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=ko&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/ociduet.ko.gif) | 승인 뒤 태그가 D1에서 D2로 이동 | D1을 다이제스트로 복사해도 B의 태그는 B0 유지 |

### 두 노드의 기록을 읽는 법

A와 B는 비교할 두 사본입니다. SQLite에서는 같은 컴퓨터에 둔 두 파일이고, 위의 SeaweedFS 실험에서는 B가 파일 100개를 보내고 A가 받습니다. etcd의 첫 그림은 투표권 수를, 그다음부터는 요청 건수를 표시합니다.

화살표는 복사 방향입니다. ×는 전송 중단, 물음표는 아직 확인하지 못한 값, 일시 정지 기호는 작업 보류를 뜻합니다. 두 값이 같다는 표시만으로 쓰기를 재개하면 안 됩니다.

직접 [두 백업을 복원](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)한 뒤 [팀 훈련표](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=ko)에 결과를 남기세요. 실제 요청 번호와 데이터는 사내 기록에만 보관하세요. 기존 쓰기 경로의 차단을 입증할 수 없으면 [쓰기를 보류](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)합니다.

### A를 다시 켠 뒤 B에서 읽힌 파일은 몇 개였을까요?

이번에는 A에서 B로 파일 12개를 보냈습니다. [두 실험을 나란히 열고](https://fjvbn2003.github.io/duet-lab/scans.html?lang=ko) **재개 전**을 눌러 보세요. 로그에 파일 이름이 하나도 보이지 않을 때 A를 강제 종료했다면 두 실험에서 B가 읽은 파일은 같을까요?

한쪽에서는 두 개, 다른 쪽에서는 열두 개였습니다. 다시 읽어도 각 실험의 결과는 그대로였습니다. [강제 종료 대신 종료를 요청한 기록](https://fjvbn2003.github.io/duet-lab/scans.html?lang=ko&mode=stop&step=2)도 보세요. 동기화를 멈춘 실험에서 A의 종료 코드는 0이었습니다. B에서 읽지 못한 번호는 무엇인가요?

**인쇄**를 누르면 첫 장에 질문 세 개, 다음 장에 실제 결과가 나옵니다. **오프라인 저장**을 누르면 한국어와 영어가 한 파일에 담깁니다.

### 주문 2번은 A에, 3번은 B에

[PostgreSQL의 수동 전환을 여덟 장면으로 보기](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko). 다섯 번째 장면에서 B의 쓰기 권한과 프록시가 가리키는 서버를 비교하세요. 권한만 바꾸면 주문은 어디로 갈까요?

그림의 숫자는 주문 번호입니다. 35번씩 시도한 연결 시험에는 별도의 테이블을 썼습니다. [시험 기록](https://github.com/fjvbn2003/duet-lab/blob/main/examples/approved_route/observed.json)에는 버전별로 두 서버에서 읽은 주문 목록이 남아 있습니다.

### 오프라인과 인쇄

- 그림은 공개 실험을 재구성했습니다. 재생 중 실제 서버에 접근하거나 쓰기 경로를 변경하지 않습니다. 선택한 답은 전송하거나 저장하지 않습니다.
- 주소를 복사하면 같은 도구와 언어, 장면을 공유할 수 있습니다. 재생 버튼에 초점을 두고 좌우 방향키로 이동하거나 Esc로 멈추세요. 시스템에서 동작 줄이기를 켜면 전송 애니메이션을 생략합니다.
- 연습 화면 하단의 **오프라인 저장**을 눌러 받은 HTML 파일을 브라우저에서 여세요. [저장소의 HTML 원본](https://github.com/fjvbn2003/duet-lab/blob/main/docs/flow.html)도 사용할 수 있습니다. 외부 근거와 다른 실습으로 이동하려면 인터넷이나 전체 소스가 필요합니다. 스크립트를 끄면 두 언어의 모든 기록과 해설을 읽을 수 있습니다.
- 상단 **인쇄**는 현재 사례를, 하단 **12개 사례 모두 인쇄**는 현재 언어의 전체 사례를 출력합니다. 그림은 모두 판단 지점을 보여 줍니다. 이미 배포된 평가판 v0.1.0-rc.2에는 이 페이지가 없습니다.

---

[주문 두 건 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO) · [도구 12개 비교하기](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool-KO)
