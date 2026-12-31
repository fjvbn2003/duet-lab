# B로 쓰기를 넘겨도 될까요?

[English](manual.md) · [네 가지 결정 연습하기](https://fjvbn2003.github.io/duet-lab/manual.html?lang=ko) · [여섯 엔진의 실험 원본](../examples/handovers.json)

A가 응답하지 않습니다. B에서는 어제 들어온 주문을 읽을 수 있습니다.
A의 전원이 꺼졌는지, 두 노드 사이의 연결만 끊겼는지 B 혼자서 판단할 수 없습니다.
**쓰기 요청을 일시 중지하고 B의 현재 역할을 유지하세요.** 타임아웃이나
정상 상태 표시, 백업 복원 성공만으로 쓰기 경로를 바꾸면 안 됩니다.

서비스 노드는 두 개이며 쓰기 경로는 운영자가 결정합니다. 브라우저 실습은
실제 호스트에 접속하거나 승격 명령을 만들지 않습니다. 저장소를 내려받은 뒤
[manual.html](manual.html)을 열면 인터넷 없이도 연습할 수 있습니다.
Tab으로 이동하고 Enter로 선택하세요. 언어를 바꿔도 진행 중인 단계가 유지됩니다.

앱 권한을 옮기기 전에 기존 서버가 정지하면 [쓰기 노드 정지 시험](isolated-writer.ko.md)을
참고하세요. 세 엔진 모두 조회에는 응답했지만 10건씩 누락됐습니다.

[A가 복구된 직후의 실험 기록](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko&step=4)에서는
앱 권한이 있던 A가 정상으로 돌아와도 연결 35건이 모두 끊겼습니다.
[승인이 필요한 HAProxy 예제](../examples/approved_route/README.ko.md)는 장애를 감지한 뒤 연결을 닫아 둡니다.
DB에 직접 연결한 세션은 따로 막아야 합니다.

## 앱 연결은 0개인데 주문 한 건이 대기 중입니다

새 주문을 거부하는지 확인했다면, 그전에 시작한 거래도 살펴보세요.
앱 연결이 끝나도 확정이나 취소를 기다리는 거래가 남을 수 있습니다.
[수동 전환 실습](https://fjvbn2003.github.io/duet-lab/manual.html?engine=mariadb&lang=ko)의 세 번째 질문에서 두 서버의 쓰기를 막은 채 아래 상황을 비교해 보세요.

- **PostgreSQL**에서 [주문 2번은 연결이 끝난 뒤에 확정됐습니다](https://fjvbn2003.github.io/duet-lab/route.html?lang=ko#prepared-ko).
  앱의 실제 로그인 이름으로 [남은 세션과 준비된 거래](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.ko.md)를 확인합니다.
- **MariaDB**의 [두 사본에서 각각 대기 1건](https://fjvbn2003.github.io/duet-lab/xa.html?lang=ko)이 나왔습니다.
  [거래 식별자를 대조](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.ko.md)하니 같은 주문이었습니다.
  건수만 보고 더하거나 같은 거래라고 단정하지 마세요.

두 검사 옵션은 RC2 이후에 추가됐습니다. 아래 표의 명령을 쓰기 전 설치한 도구의
`check --help`를 확인하세요. 옵션이 없거나 결과가 불분명하면 **양쪽 쓰기를 닫아 둡니다.**
거래 관리자 기록에서 원래 결정을 확인하고 복구 절차에 따라 처리한 뒤 두 서버를 다시 검사하세요.
대기가 0건이어도 주문이 확정됐는지 취소됐는지는 알 수 없습니다. 주문 내용과 앱의 응답 기록을 대조해야 합니다.
거래 식별자는 공개 이슈에 올리지 마세요.

## 장애 전에 준비할 일

1. 서비스 담당자, 두 호스트에 독립적으로 접근할 수 있는 운영자, 손실을
   승인할 책임자를 정합니다. 업무상 허용하는 손실과 복구 시간 목표를
   정하고 실제와 비슷한 부하에서 달성 가능한지 따로 검증합니다.
2. 오래된 DNS 기록, 연결 풀, 큐 소비자, 배치 작업, 관리자 계정과
   저장소 직접 접근을 포함해 쓰기 경로를 파악합니다. 기존에 쓰기가 되던
   계정도 확실히 막을 수 있는지 시험합니다. 전원 차단과 재시작 방지에
   사용할 독립적인 제어 경로를 확보합니다.
3. 복제 경로와 앱 경로를 분리합니다. 상대 호스트를 인증하고 연결을
   암호화한 뒤 필요한 프로세스에만 접근을 허용합니다. 허용과 거부를
   둘 다 시험합니다. [실습용 WireGuard 구성](#실습용-전용-연결)과
   서비스 기동 순서를 포함한 VM 재부팅 시험을 함께 진행합니다.
4. 과거 시점으로 복원할 수 있는 별도 백업과 클라이언트의 성공 기록을
   보관합니다. 격리된 저장소에 복원해 마감한 구간의 성공 기록과 대조합니다.
   두 사본에서 같은 요청이 빠질 수 있습니다. [네 건으로 복원 연습하기](restore.ko.md)

## 엔진별 절차 선택

설치 버전과 현재 설정, 서비스 관리자의 재시작 정책을 먼저 확인하세요.
표의 첫 세 실습은 A의 정지를 확인한 후에만 전환합니다. 나머지 세 실습은
**양쪽 모두 관리 가능**하고 앱 쓰기가 양쪽에서 동시에 닫혀 있는 구간이 필요합니다.

| 엔진 | B를 열기 전에 확인할 조건 | 실습 |
| --- | --- | --- |
| [Valkey](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/recovery.ko.md) | A의 전원 차단, 복제 이력과 ID, 오프셋을 확인합니다. A가 돌아오면 공개 포트 없이 격리된 상태로 점검합니다. | [복제본](https://fjvbn2003.github.io/duet-lab/manual.html?engine=valkey&lang=ko) |
| [etcd](https://github.com/fjvbn2003/etcdduet/blob/main/docs/recovery.ko.md) | 살아 있는 학습 멤버에서 클러스터, 멤버, 세대와 리비전을 확인합니다. 기존 데이터를 보존한 뒤 재합류시킵니다. | [학습 멤버](https://fjvbn2003.github.io/duet-lab/manual.html?engine=etcd&lang=ko) |
| [ClickHouse](https://github.com/fjvbn2003/clickduet/blob/main/docs/recovery.ko.md) | Keeper 세대, 로그 위치, 복제 큐와 테이블 데이터를 확인합니다. 기존 Keeper의 격리를 유지합니다. | [팔로워](https://fjvbn2003.github.io/duet-lab/manual.html?engine=clickhouse&lang=ko) |
| [PostgreSQL](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.ko.md) | 양쪽 앱 변경 권한을 회수합니다. `pgduet check --app-role orders_app --writer none --check-drain --json`에서 실제 역할명을 사용합니다. 부여 권한, 소유자와 높은 권한으로 실행되는 함수도 검사합니다. | [권한 회수](https://fjvbn2003.github.io/duet-lab/manual.html?engine=postgres&lang=ko) |
| [MariaDB](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.ko.md) | 양쪽에 `--read-only`로 기동합니다. 양쪽에서 앱 계정의 INSERT 거부를 확인하고 `mariaduet check --writer none --check-xa --json`으로 미결 거래를 검사합니다. [제한을 우회할 수 있는 계정](https://mariadb.com/docs/server/ha-and-performance/standard-replication/read-only-replicas)은 제외합니다. | [읽기 전용 재시작](https://fjvbn2003.github.io/duet-lab/manual.html?engine=mariadb&lang=ko) |
| [SeaweedFS](https://github.com/fjvbn2003/weedduet/blob/main/docs/s3.ko.md) | 앱은 S3 게이트웨이로만 연결합니다. 기존 키를 폐기하고 읽기 전용 키로 서명한 PUT과 DELETE가 거부되는지 확인합니다. 쓰기가 가능한 파일러는 해당 호스트와 상대 복제 노드만 접근하게 합니다. | [키 교체](https://fjvbn2003.github.io/duet-lab/manual.html?engine=seaweedfs&lang=ko) |

위 제한은 별도 설정이 필요합니다. 양방향 쓰기 환경이나 접근 제한이 없는
파일러는 경로를 차단할 때까지 계속 쓰기를 받습니다. SQL과 S3 실습에서 A를
제어할 수 없다면 중단하세요. B에서 조회가 된다는 사실로 A의 쓰기 중단을 입증할 수 없습니다.

## 장애 대응 순서

1. **쓰기 중지.** 자동 재시도를 끄고 진행 중인 트랜잭션을 정리합니다.
   성공 요청과 결과가 불명확한 요청을 따로 기록합니다. 기존 연결까지
   포함해 양쪽의 앱 요청을 차단합니다. 로그와 독립 백업을 보존합니다.
   복구용 특권 계정을 앱에 제공하지 않습니다.
2. **격리 입증.** 쓰기 노드를 잃었다면 별도 전원이나 관리 경로로
   장비 식별자, 전원 정지, 실행 인스턴스 부재, 자동 재시작 방지를
   확인합니다. 앱이 쓰던 경로에서도 시험합니다. [KubeVirt](https://kubevirt.io/user-guide/compute/run_strategies/)
   실험에서는 VM과 그 인스턴스, 실행 Pod까지 확인했습니다. 물리 노드가
   응답하지 않는 상황에서 API에 VM이 보이지 않는 것만으로 전원 차단을
   입증할 수 없습니다. 독립적인 확인이 끝날 때까지 쓰기를 중지합니다.
   계획된 앱 전환은 실제 계정으로 양쪽 쓰기 거부를 확인합니다.
   기존 세션과 새 연결 모두 확인하세요.
3. **대조.** 원본을 보존하고 격리된 사본에서 출처와 시점, 복제 상태,
   업무 규칙 충족 여부를 확인합니다. 양쪽 내보내기 파일이 있으면 같은
   마감 구간의 [클라이언트 기록과 A, B 대조](reconciliation.ko.md)를 실행합니다.
   종료 코드 1은 불일치, 2는 검증 실패입니다. 둘 다 중단해야 합니다.
   B만 남았다면 빠진 증거를 명시하고 다른 독립 기록에서 손실을 조사합니다.
   없는 파일은 일치로 간주하지 않습니다.
4. **결정.** 격리나 검증 범위, 승인 여부가 불명확하면 쓰기를 계속
   닫아 둡니다. Valkey, etcd, ClickHouse는 B에서 `promote --plan`을
   검토합니다. 운영자가 현재 계획을 승인하기 직전에 격리를 재확인합니다.
   일회용 코드는 5분 후 만료됩니다. `--peer-fenced`의 기록 번호는
   운영자의 확인을 남기는 용도입니다. A의 전원을 제어하지 않습니다.
   엔진별 절차를 따르고 명시적으로 수용한 손실을 기록합니다.
   SQL과 S3는 양쪽 복제와 내용 대조를 마친 뒤 B에만 쓰기를 허용합니다.
5. **단계적 재개.** A를 막은 상태로 B에서 업무에 영향을 주지 않는
   고유한 시험 요청을 쓰고 다시 읽습니다. A는 앱 경로에서 거부되는지
   확인합니다. 트래픽을 열면서 오류, 중복과 새 성공 기록을 관찰합니다.
   엔진별 절차로 A를 B 아래에 합류시키고 A로 가는 앱 요청을 막은 채
   다시 대조합니다. MariaDB 실험의 읽기 전용 설정은 B도 재시작하면
   다시 쓰기가 닫힙니다. 기동할 때마다 권한을 재확인합니다.

B가 새 쓰기를 한 건이라도 받았다면 기존 디스크로 경로를 되돌릴 때 그 쓰기가
사라질 수 있습니다. 다시 중지하고 두 이력을 모두 보존해 대조합니다.
실패한 단계를 재시도하기 위해 기존 컨테이너를 직접 켜거나 저장소를 비우지 마세요.

## 결정 기록

비공개 장애 기록에 아래 표를 복사해 사용하세요. 자격 증명, 승인 코드,
원문 데이터와 개인정보를 제외합니다. 확인할 수 없는 항목은 보류로 명시합니다.

| 항목 | 남길 증거 |
| --- | --- |
| 구간과 책임자 | 시작 UTC 시각, 서비스, 버전, 예상 쓰기 노드, 장애 번호와 담당자 |
| 중지 | 마지막 성공 요청 ID, 불명확한 결과, 연결 풀과 작업 정리 여부 |
| 격리 | 독립 확인 방법, 장비 식별자, 시각, 재시작 차단과 앱 거부 |
| 데이터 | 후보 ID, 버전 또는 오프셋, 백업, 복원 결과, 검증 범위, 예외와 책임자 결정 |
| 변경 | 운영자 승인 시각, 계획한 작업, 적용 설정과 첫 시험 성공 ID |
| 후속 확인 | A 재합류, A 쓰기 거부, 사본 일치, 업무 데이터 대조와 남은 위험 |

## 실습용 전용 연결

root 권한, wireguard-tools와 iproute2가 있는 **독립된 실습용 Linux 두 대**를
사용합니다. 사용 중이지 않은 인터페이스, 포트, 터널 주소와 전용 디렉터리를
미리 확보합니다. 실제 두 호스트 주소 사이에서만 UDP 51820을 허용합니다.
관리 연결은 따로 확보하고 앱에서 복제 포트로 향하는 통신은 차단합니다.
[WireGuard 시작 안내](https://www.wireguard.com/quickstart/)도 참고하세요.

깨끗한 두 호스트 각각에서 root로 실행합니다. 명령이 실패하면 중단합니다.
인증된 채널로 공개 키만 교환하고 상대 키를 별도로 검증합니다.
상대방의 공개 키를 `/run/duet-drill/peer.pub`에 저장합니다.

```sh
(
  set -eu
  umask 077
  mkdir /run/duet-drill
  cd /run/duet-drill
  wg genkey > private
  wg pubkey < private > local.pub
  cat local.pub
)
```

A에서는 예제 주소를 B의 실제 통신 가능한 주소로 바꿉니다. B에서는
`self`와 `peer`를 맞바꾸고 A의 실제 주소를 사용합니다. 기존 대역과
겹치지 않는 터널용 사설 IP 두 개를 선택합니다. 서비스를 연결하기 전에
양방향 경로와 최근 키 교환을 확인합니다.

```sh
(
  set -eu
  self=10.52.0.1
  peer=10.52.0.2
  endpoint=192.0.2.2
  cd /run/duet-drill
  ip link add dev duetwg0 type wireguard
  wg set duetwg0 private-key private listen-port 51820 \
    peer "$(cat peer.pub)" allowed-ips "$peer/32" endpoint "$endpoint:51820"
  ip address add "$self/32" dev duetwg0
  ip link set dev duetwg0 mtu 1320 up
  ip route add "$peer/32" dev duetwg0
  ip route get "$peer"
)
```

**두 호스트 모두** 설정한 뒤 ICMP를 허용했다면 A에서
`ping -I duetwg0 -c 3 10.52.0.2`를 실행하고 B에서도 반대로 실행합니다.
둘 다 `wg show duetwg0 latest-handshakes`를 확인합니다. 서비스는 보호된
경로에만 바인딩하고 다른 인터페이스에서 닿지 않는지 시험합니다.
신뢰하지 않는 실습용 클라이언트에서 컨테이너 공개 포트도 검사합니다.
[Docker 포트 공개 안내](https://docs.docker.com/engine/network/port-publishing/)를 참고하세요.

임시 구성으로 기동 유닛을 변경하지 않으며 키는 `/run`에 둡니다. 실습
서비스를 먼저 중지한 뒤 직접 만든 인터페이스만 `ip link delete dev duetwg0`로
제거합니다. 실습 디렉터리에서 두 공개 키 파일과 개인 키를 지우고 빈 디렉터리를
제거합니다. 상시 운영을 검토하기 전에 안전한 키 배포와 기동 순서를 별도로 연습하세요.
