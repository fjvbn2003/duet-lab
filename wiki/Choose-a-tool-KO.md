[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool)

## 도구 12개 비교하기

서비스 이름은 브라우저 실습을, 프로젝트 이름은 소스와 실행 방법을 엽니다. 각 서비스의 **사례**에서 실험 결과와 중단 조건을 확인하세요. [기존 도구와 조건별로 비교](https://fjvbn2003.github.io/duet-lab/compare.html?lang=ko)하세요.

### 두 노드 서비스

| 서비스 | 재현할 동작 | 피해야 할 용도나 가정 |
| --- | --- | --- |
| [PostgreSQL](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=ko) · [pgduet](https://github.com/fjvbn2003/pgduet) · [사례 · 이전 행](https://github.com/fjvbn2003/pgduet/wiki) | 서로 다른 두 편집이 충돌하면 어느 행이 남는지 확인 | 두 차감이 모두 반영돼야 하는 잔액 |
| [MariaDB](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=ko) · [mariaduet](https://github.com/fjvbn2003/mariaduet) · [사례 · 읽기 지연](https://github.com/fjvbn2003/mariaduet/wiki) | 복제 수신과 조회 가능 시점을 구별 | 두 곳에 쓸 수 있다는 사실을 합의로 간주 |
| [Valkey](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=ko) · [valkeyduet](https://github.com/fjvbn2003/valkeyduet) · [사례 · 쓰기 128건](https://github.com/fjvbn2003/valkeyduet/wiki) | 복제 지연과 쓰기 거부, 수동 전환을 연습 | 복제본이 응답하면 마지막 쓰기도 보존된다는 가정 |
| [ClickHouse](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=ko) · [clickduet](https://github.com/fjvbn2003/clickduet) · [사례 · 오류 319](https://github.com/fjvbn2003/clickduet/wiki) | 응답이 불확실한 삽입과 복제된 파트 대조 | 시간이 초과될 때마다 새 삽입 |
| [etcd](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=ko) · [etcdduet](https://github.com/fjvbn2003/etcdduet) · [사례 · 투표자 중단](https://github.com/fjvbn2003/etcdduet/wiki) | 투표자 한 대와 학습자 한 대에서 리비전 대조 | 학습자가 스스로 새 리더를 선출 |
| [SeaweedFS](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=ko) · [weedduet](https://github.com/fjvbn2003/weedduet) · [사례 · 파일 28개 누락](https://github.com/fjvbn2003/weedduet/wiki) | 하트비트와 실제 파일 바이트 대조 | 삭제를 확인하지 않고 사본 복원 |

### 백업과 전송

| 서비스 | 재현할 동작 | 피해야 할 용도나 가정 |
| --- | --- | --- |
| [SQLite](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=ko) · [sqliteduet](https://github.com/fjvbn2003/sqliteduet) · [사례 · 주문 누락](https://github.com/fjvbn2003/sqliteduet/wiki) | 새 요청과 인증된 스냅샷 연결 | 두 백업 사이 임의 시점 복원 |
| [CouchDB](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=ko) · [couchduet](https://github.com/fjvbn2003/couchduet) · [사례 · 청구서 삭제](https://github.com/fjvbn2003/couchduet/wiki) | 문서와 첨부 파일 검토 후 충돌 시 중단 | 삭제와 모든 변경 이력을 자동 전파 |
| [NATS JetStream](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=ko) · [natsduet](https://github.com/fjvbn2003/natsduet) · [사례 · 메시지 2번](https://github.com/fjvbn2003/natsduet/wiki) | 기존 메시지 일치 여부를 확인한 뒤 빠진 뒷부분 재생 | 순번 공백 또는 소비자 상태 복원 |
| [S3](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=ko) · [s3duet](https://github.com/fjvbn2003/s3duet) · [사례 · 키 충돌](https://github.com/fjvbn2003/s3duet/wiki) | 변하지 않는 작은 범위에 없는 키만 추가 | 버전·삭제 표식·ACL 전체 이전 |
| [OCI](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=ko) · [ociduet](https://github.com/fjvbn2003/ociduet) · [사례 · 태그 변경](https://github.com/fjvbn2003/ociduet/wiki) | 다중 플랫폼 이미지를 다이제스트로 확인해 복사 | 서명과 관련 증명을 모두 함께 전송 |
| [Git](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=ko) · [gitduet](https://github.com/fjvbn2003/gitduet) · [사례 · 브랜치 삭제](https://github.com/fjvbn2003/gitduet/wiki) | 브랜치를 앞으로만 갱신하고 변경된 태그 거부 | LFS 파일과 호스팅 메타데이터까지 백업 |

### 선택 예시

- 결제 원장은 PostgreSQL 단일 쓰기와 동기 복제를 먼저 검토하세요. B가 끊겨도 응답해야 하는지에 따라 지연과 손실 위험이 달라집니다. [실제 거래 설정별 결과](https://github.com/fjvbn2003/duet-lab/blob/main/docs/postgres.ko.md)를 확인하세요.
- Git 저장소를 완전히 같은 상태로 유지해야 한다면 삭제도 전파하는 미러가 더 자연스럽습니다. 목적지 브랜치를 보존하고 태그 변경을 거부하려면 `gitduet`을 검토하세요.
- SQLite의 두 스냅샷 사이에 생겼다 지워진 주문까지 찾아야 한다면 [Litestream과 대조한 결과](https://github.com/fjvbn2003/duet-lab/blob/main/docs/sqlite.ko.md)를 보세요.

[비교표와 근거](https://github.com/fjvbn2003/duet-lab/blob/main/docs/compare.ko.md)는 직접 재현한 관측과 기존 프로젝트의 문서에 근거한 설명을 구분합니다.

---

[그림으로 보는 복구 사례 12개](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills-KO) · [시험한 버전과 업그레이드 점검](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)
