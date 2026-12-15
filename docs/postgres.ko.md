# PostgreSQL은 언제 성공 응답을 보낼까요?

[English](postgres.md) · [도구 비교](compare.ko.md#pgduet) · [시험 코드](../duet_lab/postgres_control.py) · [macOS 기록](../examples/postgres.json) · [Ubuntu 기록](../examples/postgres.linux.json)

같은 PostgreSQL 16.16 이미지로 설정마다 서버 두 대를 새로 띄웠습니다.
양쪽에서 `v1`을 읽은 뒤 복제망을 끊고 A에 `v2`를 한 번만 삽입했습니다.
다른 세션으로 두 노드를 각각 읽고, 같은 두 노드의 연결을 복구한 뒤
역할과 두 행 전체를 확인했습니다. 어떤 노드도 승격하지 않았습니다.
macOS arm64와 Ubuntu amd64에서 결과가 같았습니다.

| 구성 | 단절 중 A / B | 성공 응답 시점 | 응답 직후 B 읽기 |
| --- | --- | --- | --- |
| 내장 비동기 스트리밍 | v2 / v1 | 단절 중 | v1 |
| 대기 서버 지정과 `remote_apply` | v1 / v1 | 재연결 후 | v2 |
| 같은 동기 구성에서 해당 거래만 `local` | v2 / v1 | 단절 중 | v1 |
| pgduet으로 A에서만 쓰기 | v2 / v1 | 단절 중 | v1 |

**성공한 결제가 다른 노드에도 반영돼야 한다면** 단일 쓰기와
[동기식 스트리밍 복제](https://www.postgresql.org/docs/16/warm-standby.html#SYNCHRONOUS-REPLICATION)를
먼저 검토하세요. 승격은 운영자가 결정합니다. 대기 서버를 잃으면 커밋이
기다리면서 연결 풀이 소진될 수 있으므로 요청 제한과 결과 미상 거래 처리
절차도 필요합니다. 망 단절 중 양쪽에서 편집해야 하고 행마다 한 버전만 남겨도
된다면 실제 충돌 사례를 [pgduet](https://github.com/fjvbn2003/pgduet)으로
시험하세요. 앱 쓰기 권한을 한쪽에만 줘도 pgduet은 비동기로 동작합니다.

## 직접 재현하기

일회용 로컬 Docker 환경과 Python 3.9 이상, Bash가 필요합니다.
신뢰할 수 있는 저장소 사본에서 실행하세요. [버전을 고정한 소스와 이미지](../engines.lock.json)를
받아 빈 데이터베이스와 합성 데이터, 임의 계정 비밀번호, 격리된 복제 주소를
사용합니다. 운영 DB의 주소는 입력받지 않고 호스트에 포트를 공개하지 않습니다.
JSON 저장 경로는 새 파일을 지정하세요.

```sh
./duet-lab compare-postgres --json commits.json
```

처음 세 구성은 A의 [기본 백업](https://www.postgresql.org/docs/16/app-pgbasebackup.html)을
B로 받아 복구 모드로 시작했습니다. A에서 `duet_b` 한 대만 스트리밍 중인지
확인했습니다. 첫 번째 구성은 동기 대기 서버를 지정하지 않았습니다.
두 번째와 세 번째는 `synchronous_standby_names = 'FIRST 1 (duet_b)'`와
`synchronous_commit = 'remote_apply'`를 확인했습니다. 세 번째는 `v2`를
삽입한 거래의 설정만 바꾼 뒤 새 연결에서 서버 기본값이 그대로인지 확인했습니다.
마지막 구성은 같은 테이블에 양방향 논리 복제를 설정하고 A에서만 썼습니다.

[pg_stat_activity](https://www.postgresql.org/docs/16/monitoring-stats.html)에서
진행 중인 삽입문을 정확히 찾습니다. 동기 대기를 확인하려면 1초 이상 간격으로
두 번 조회해 모두 `IPC` 유형의 `SyncRep` 대기 상태이고 클라이언트도 응답을
기다려야 합니다. 시간 초과나 쿼리 지연, 클라이언트 오류만으로는 통과하지
못합니다. 재연결 후 원래 요청이 재시도 없이 성공하고 직후 B에서 `v2`가
읽혀야 합니다. 다른 세 구성에서는 **재연결 전** 성공 응답과 B의 이전 값을
확인했습니다. 마지막에는 모두 `v2 / v2`였습니다.

## 실제 쓰기 경로 점검

- A가 연결된 대기 서버 이름과 스트리밍 상태, 동기 대상 여부를 확인하고
  B가 복구 모드인지 확인하세요. 풀이나 세션을 초기화한 **실제 앱 거래 안에서**
  [커밋 설정](https://www.postgresql.org/docs/16/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT)을
  확인하세요. 동기 대기 서버가 없을 때 `on`은 로컬 디스크 기록까지만 기다립니다.
  대기 서버가 있어도 원격 디스크 기록과 쿼리에서 읽을 수 있는 시점은 다릅니다.
- 응답이 끊긴 요청은 ID를 보존하고 다시 처리하기 전에 커밋 여부를 조사하세요.
  응답만으로 결과를 알 수 없습니다. [독립적인 성공 기록](reconciliation.ko.md)과도 대조하세요.
- 복구 시 기존 서버의 쓰기를 외부에서 차단하고 백업, 로그, 업무 기록을
  확인한 뒤 운영자가 역할 변경을 결정합니다.

각 쌍은 한 호스트에 배치했습니다. 이 시험은 한 건의 삽입에 대해 망 단절 중
언제 응답하고 무엇이 보이는지 확인했습니다. 충돌이나 전원 장애 후의 내구성,
처리량, 최대 지연, 장애 시 진행 중인 거래 전체와 전환 관리자는 평가하지 않았습니다.
