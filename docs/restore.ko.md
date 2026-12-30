# 복원은 끝났는데 03과 04가 없다

[English](restore.md) · [두 백업 나란히 보기](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=ko&after=both) · [Duet Lab](../README.ko.md)

etcd 스냅샷이 두 개 있습니다. 둘 다 20,512바이트이고, 각각 백업할 때 기록해 둔
SHA-256과 일치했습니다. 두 파일을 따로 복원해 보니 결과가 달랐습니다.

| 백업을 뜬 때 | 파일 크기 | 복원한 요청 ID | 앱은 성공으로 기록했지만 복원본에는 없는 ID |
| --- | ---: | --- | --- |
| 02 직후 | 20,512바이트 | 01, 02 | 03, 04 |
| 04 직후 | 20,512바이트 | 01, 02, 03, 04 | 없음 |

화면에서는 번호를 두 자리로 맞췄습니다. 03을 찾으려면 [시험 코드](../duet_lab/events.py)에서
키 `event/3`과 값 `v3`를 확인하세요.

첫 백업이 끝난 뒤에 A가 03과 04를 받았습니다. 첫 파일이 온전해도 그 이후의 쓰기는
들어 있지 않습니다. 이 두 파일의 해시는 서로 다릅니다. [macOS 기록](../examples/restores.json)과
[Ubuntu 기록](../examples/restores.linux.json)에서 `"engine": "etcd"`를 찾으면 두 시점의
수치를 확인할 수 있습니다. 직접 실험하면 파일 크기와 해시는 달라질 수 있습니다.

**교대 훈련** · [비교 화면](https://fjvbn2003.github.io/duet-lab/recovery.html?engine=etcd&lang=ko&after=both)에서
‘두 복원 결과 인쇄’를 누르세요. 첫 백업만 남았다고 가정하고, 누락된 요청 번호와
당시 응답을 찾을 곳을 적어 보세요. 함께 훈련하는 사람에게 그 기록을 보여 줄 수 있나요?

## 격리된 시험 장비에서 실행하기

Linux 또는 macOS에 유닉스 소켓으로 연결하는 로컬 Docker Engine과 Python 3.9
이상, Bash, OpenSSL이 필요합니다. 이미지와 임시 노드 두 대를 위한 공간을 확보하세요.
저장소 루트에서 실행하면 [고정된 도구](../clients.lock.json)와 [이미지](../engines.lock.json)를
확인합니다. 외부 서버 주소, 사용자 백업, 운영 대상은 입력받지 않습니다.
결과 파일은 새 이름을 사용하세요.

```sh
./duet-lab restore postgres --json pg.json --report pg.html
./duet-lab restore all --json drills.json --report restores.html
./duet-lab replay drills.json --report reviewed.html
cmp restores.html reviewed.html
```

etcd만 실험하려면 같은 환경에서 다음 명령을 실행하세요. `cmp`가 아무것도 출력하지 않고 종료 코드 0으로 끝나면 최초 보고서와 재생한 보고서가 같습니다.

```sh
./duet-lab restore etcd --json etcd.json --report etcd.html
./duet-lab replay etcd.json --report etcd-replay.html
cmp etcd.html etcd-replay.html
```

[macOS 기록](../examples/restores.json)과 [Ubuntu 기록](../examples/restores.linux.json)은
네트워크 없이 다시 볼 수 있습니다.

```sh
./duet-lab replay examples/restores.linux.json --report linux.html
```

### 격리한 서버가 준비되지 않으면

준비 여부를 확인할 수 없으면 실습이 중단됩니다. 원본 백업을 보존하고 트래픽을
옮기지 마세요. 엔진 이름과 두 종료 코드를 구분해서 확인합니다.

```text
Cannot start isolated mariadb (container exited, exit 37, OOMKilled=false, probe exit 1).
```

시험용 프로세스를 의도적으로 종료한 예입니다. `37`은 컨테이너의 프로세스,
`1`은 준비 확인 명령이 반환했습니다. 서버가 확인 전에 멈추면 프로세스의
종료 코드가 0이어도 실습은 실패합니다. `OOMKilled=true`라면 메모리 제한과
호스트 메모리 부족 여부를 확인합니다. 120초가 지나 `running`이 표시되면
조회 시점에 프로세스가 실행 중이었다는 뜻입니다. 디스크 여유 공간, 저장 장치
지연, 가용 메모리를 확인한 뒤 부하가 없는 장비에서 새 결과 파일명으로 다시
실습하세요. 시간 초과만으로 원인이나 백업의 복원 가능 여부를 판단할 수 없습니다.

Lab은 준비 여부만 다시 확인합니다. 실패한 서버를 재기동하거나 가져오기를
반복하지 않습니다. Docker 오류가 나면 더 일찍 중단할 수 있습니다. 메시지는
[Docker inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)의
일부 상태만 사용하며 서버 로그, 인증 정보와 컨테이너 ID를 표시하지 않습니다.
현장 진단 자료는 비공개로 보관하세요.

## 실험 순서

1. A와 B를 시작합니다. A에 불변 이벤트 01과 02를 기록하고 성공 응답을
   받은 요청만 클라이언트에 따로 남깁니다. 양쪽에서 ID와 본문을 확인한 뒤 A의
   첫 백업을 만듭니다.
2. 복제 연결을 끊고 A에 03과 04를 씁니다. 상태 검사에서 장애를 확인한 뒤
   인증한 세 자료를 대조합니다. A에는 네 건이 있고 B에는 마지막 두 건이 없습니다.
3. 재연결 후 양쪽이 클라이언트와 일치하면 A를 다시 백업합니다. 도구별 검증을
   마치고 **두 서비스 노드를 모두 정리합니다**. 정리가 실패하면 복원하지 않습니다.
4. 백업을 하나씩 [네트워크가 비활성화된 컨테이너](https://docs.docker.com/engine/network/drivers/none/)에서
   복원합니다. 첫 복원 환경을 정리한 뒤 다음 백업을 읽습니다. 백업할 때의 크기와
   SHA-256을 확인하고, 모든 요청 ID와 본문을 백업 시점의 데이터 및 클라이언트의
   성공 응답 네 건과 대조합니다.

쓰기는 A에서만 수행하며 자동 승격이나 트래픽 변경은 없습니다. 이전 백업 이후의
쓰기까지 복구하려면 추가 자료가 필요합니다. 종료 코드 0은 **실험에서 예상한 누락과
최신 백업의 일치가 모두 관찰됐다**는 뜻입니다. 운영 서비스 전환은 별도로 승인하세요.

## 엔진별 복원 범위

| 엔진 인자 | 실제 복원한 내용 | 확인하지 않은 범위 |
| --- | --- | --- |
| `postgres` | `app`의 [pg_dump 아카이브](https://www.postgresql.org/docs/16/app-pgdump.html)를 [pg_restore](https://www.postgresql.org/docs/16/app-pgrestore.html)로 한 트랜잭션에 복원 | 전역 역할, 논리 복제 발행·구독, WAL 복구 |
| `mariadb` | [mariadb-dump](https://mariadb.com/docs/server/clients-and-utilities/backup-restore-and-import-clients/mariadb-dump)로 일관된 트랜잭션에서 내보낸 InnoDB 실험 DB를 새 인스턴스에 복원 | 계정, 복제 상태, 바이너리 로그 재생 |
| `valkey` | 동기식 [RDB 스냅샷](https://valkey.io/topics/persistence/)을 `valkey-check-rdb`로 검사하고 빈 서버에 로드 | AOF 복구, 중단 중 만료, 애플리케이션 캐시 |
| `etcd` | `etcdduet backup` 결과를 [etcdutl snapshot restore](https://etcd.io/docs/v3.7/op-guide/recovery/)로 복원한 뒤 격리된 멤버에서 TLS 인증 후 조회 | 운영 멤버십 변경, 리비전 증가, 외부 감시 클라이언트 |
| `clickhouse` | `app.events`의 [Native](https://clickhouse.com/docs/interfaces/formats/Native) 행을 [clickhouse local](https://clickhouse.com/docs/operations/utilities/clickhouse-local)의 새 MergeTree 테이블에 복원 | 다른 테이블, 원래 DDL, Keeper 상태와 권한 |
| `seaweedfs` | [Filer API](https://github.com/seaweedfs/seaweedfs/wiki/Filer-Server-API)로 `/events` 아래에 있는 실험 파일의 이름과 내용을 새 filer에 복원 | 파일 메타데이터, 볼륨 배치, 권한, 버전과 다른 객체 |

macOS arm64의 Docker Desktop과 KubeVirt에 올린 Ubuntu amd64의 Docker에서
각각 여섯 엔진을 실행했습니다. 측정 시간에는 격리 컨테이너 기동과 정리, 데이터 조회,
해시 검증이 포함됩니다. 최초 노드 구성과 이미지 다운로드 시간은 제외됩니다.
이벤트 네 건의 결과로 운영 복구 시간이나 최대 손실량을 예측할 수 없습니다.

[실험 데이터](../duet_lab/events.py), [실행 순서](../duet_lab/restore.py),
[격리 복원 코드](../duet_lab/isolated.py), [기록 검사](../duet_lab/recovery_view.py)를
확인할 수 있습니다. 성공 뒤에는 건수와 시간, 해시, 공개된 버전 정보가 남습니다.
재생 시 형식과 결과의 일관성을 검사하지만 JSON 파일만으로 실행 주체를 증명할 수는 없습니다.

## 실제 서비스에서 확인할 점

허용 손실량과 최대 중단 시간을 정하세요. 시점별 백업을 두 호스트와 분리해 보관합니다.
운영과 같은 규모의 데이터, 스키마, 계정 권한, 비밀 정보, 복구 경로를 별도 환경에서
검증하세요. 처리 결과가 불분명한 요청도 추적하고 [성공 응답 기록을 대조](reconciliation.ko.md)하세요.
기존 쓰기 노드를 독립적으로 격리한 뒤 담당 운영자가 차이와 복구 결과를 검토하고
트래픽 재개를 승인해야 합니다.
