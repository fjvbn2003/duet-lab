# Valkey 두 대가 모두 주 서버로 보일 때

[English](roles.md) · [여섯 장면 비교](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pair-roles-KO) · [관측 기록](../examples/role-flags.json) · [선택 규칙](roles.example.yml)

당직자가 `a = 1, b = 1`을 봤습니다. 그때 A는 주 서버였고 B는 복제본이었습니다.
시험에서 수집 대상 두 곳에 A의 응답을 보냈더니 두 곳 모두 정상으로 표시됐습니다.
기본 경보 11개와 `DuetObservationGap`은 조용했습니다.

[![A의 응답이 a와 b에 모두 기록됐다. B의 역할은 0이지만 수집 결과에 보이지 않는다.](../docs/role-flags.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Pair-roles-KO)

## 경보를 받았다면

1. **쓰기 전환을 멈추세요.** 두 서버에 동시에 쓸 수 있다면 이미 승인된 차단 절차로 쓰기를 막으세요.
   프록시를 우회한 연결과 재시도도 확인합니다. 경보에 승격이나 DNS 변경을 연결하지 마세요.
2. Prometheus의 Targets에서 최종 `job`, `instance`, 실제 수집 URL을 확인합니다.
   프록시나 서비스 주소 뒤에서 어느 호스트가 답했는지 따로 추적하세요.
   두 주소가 다르더라도 하나의 서버로 연결될 수 있습니다.
3. 관리 경로로 A와 B에 각각 접속합니다. 호스트와 실행 계정을 확인하고
   `valkeyduet check --json`의 `metrics.local_primary`, `healthy`, `reasons`와
   `valkeyduet cli ROLE`의 첫 줄을 대조하세요. 역할이 빠지면 그대로 기록하세요.
4. 두 사본에서 마지막 주문을 원래 요청 번호로 찾고 앱이 남긴 결과와 비교합니다.
   한쪽을 볼 수 없거나 결과가 다르면 두 사본을 보존합니다. 이전 쓰기 서버의 격리,
   미확정 요청 대조와 운영자 승인을 마친 뒤에만 복구를 진행하세요.

| 경보 | 수집 결과 | 먼저 볼 곳 |
| --- | --- | --- |
| `DuetPairRoleMismatch` | 둘 다 1 또는 둘 다 0 | 같은 응답을 두 번 읽었는지, 실제로 두 역할이 같은지 확인 |
| `DuetPairRoleReversed` | 1이 한 곳에 있지만 사전에 지정한 서버가 0 | 수집 주소가 뒤바뀌었는지, 승인한 변경이 있었는지 확인 |
| `DuetPairRoleUnverified` | 두 결과를 비교할 수 없는 상태가 2분 이상 지속 | 시각, 수집 성공 여부, 역할 값과 대상 목록 확인 |

처음 두 경보는 조건을 확인한 평가에서 바로 발동합니다. 마지막 경보는
조건이 처음 확인된 평가부터 시간을 잽니다. 평가 주기는 1분입니다.
수집 지연, 평가 누락과 알림 전달 시간도 따로 측정하세요.

**해제 알림을 받으셨나요?** 두 주소가 모두 응답해도 b의 값이 사라지면 불일치 경보가 꺼집니다.
상황을 종료하기 전에 [그 뒤 2분 동안 어떤 알림이 왔는지](notice.ko.md) 확인하세요.

## 격리된 Prometheus에서 먼저 확인하기

이 규칙은 `main`에서 RC2 공개 뒤에 추가했습니다. 기본 설치에 자동으로 켜지지 않습니다.
[기본 수집 설정](README.md#start-locally)을 마친 정확히 두 대에서만 사용하세요.
각 쌍마다 아래 세 가지 중 한 가지를 골라 두 호스트에 같은 도구를 사용합니다.

| 도구 | 값이 1인 곳 |
| --- | --- |
| `valkeyduet` | Valkey 주 서버 (`duet_valkeyduet_local_primary`) |
| `clickduet` | 투표권이 있는 Keeper를 실행하는 호스트 (`duet_clickduet_local_lead`) |
| `etcdduet` | 투표 멤버 (`duet_etcdduet_local_lead`). 나머지 한 대는 learner |

ClickHouse에서 이 값으로 쓰기 권한을 판정할 수 없습니다. etcd에서 `node="other"`가
보이면 세 번째 멤버가 중단됐어도 두 대용 비교를 중지합니다.
세 도구를 각각 두 VM에서 시험했습니다. 서버를 멈춰 본 실험은 Valkey 한 건입니다.

1. `monitoring` 폴더에서 원본 파일로 다음 두 명령을 실행합니다. 둘 다 `SUCCESS`가 나와야 합니다.

   ```sh
   promtool check rules rules.yml pair.example.yml roles.example.yml
   promtool test rules rules.test.yml
   ```

2. [pair.example.yml](pair.example.yml) 사본에서 `duet_watch_target` 두 곳을 실제 수집 레이블로 바꿉니다.
   각 호스트에 `duet_expected{tool="valkeyduet",pair="west"} 1`과 같은 고정 목록이 필요합니다.
   파일 안의 도구와 쌍 이름도 맞추세요.
3. [roles.example.yml](roles.example.yml) 사본에서 `duet_role_owner`를 **승인 기록상 1이어야 하는 호스트**로 지정합니다.
   예제에서는 `duet-nodes` 작업의 `duet-a.example:9100`입니다. 실제 수집 결과로 지정값을 자동 갱신하지 마세요.
   쌍을 더하려면 `job, pair, tool` 조합마다 대상 두 줄과 역할 한 줄을 추가하고 공통 규칙은 한 번만 둡니다.
4. 별도 Prometheus의 `rule_files`에 `rules.yml`과 편집한 두 파일을 각각 한 번만 넣습니다.
   `promtool check config prometheus.yml`로 확인하고 사이트 절차에 따라 다시 읽힙니다.
   몇 차례 평가 뒤 다음 식을 각각 조회하세요.

```promql
duet_role_owner{job="duet-nodes",tool="valkeyduet",pair="west"}
duet:pair_role_checked{job="duet-nodes",tool="valkeyduet",pair="west"}
duet:pair_roles_comparable{job="duet-nodes",tool="valkeyduet",pair="west"}
```

예제에서는 첫 식에 A 한 줄, 두 번째 식에 서로 다른 인스턴스 두 줄, 마지막 식에 1 한 줄이 필요합니다.
마지막 값은 **비교 가능**만 뜻합니다. 두 값이 모두 1이어도 비교 자체는 가능합니다.
`duet_role_owner`가 빠지면 그 쌍의 세 경보도 사라집니다. 별도 운영 목록과 대조하세요.

- 수집한 역할 값은 정확히 0 또는 1이어야 합니다. 두 수집기가 정상 응답하고 파일 읽기, 수집과 상태 검사가 모두 성공해야 합니다.
  같은 서버에서 역할·결과·완료 시각에 붙는 레이블을 맞추세요.
- 완료 시각은 평가 시각 기준 180초 전부터 60초 뒤까지 허용합니다.
  두 완료 시각 차이는 60초 이하여야 합니다. 수집 주기를 정할 때 지연도 감안하세요.
- 별도 시험 쌍에서 경보 발생과 해제를 당직자가 실제로 받는지 확인하세요.
  되돌리려면 추가한 파일만 이전 설정으로 복원하고 다시 검사한 뒤 적용합니다.
  기존 경보와 대상 목록이 남아 있는지 확인하세요.

## 두 VM에서 확인한 일

서로 다른 호스트에 Ubuntu 24.04 VM을 한 대씩 두고 Valkey 9.2.2를 실행했습니다.
[RC2](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)의 `collect`와 `valkeyduet`,
각 VM의 node_exporter 1.13.1을 사용했습니다. `--require-replica`를 켰고 별도 투표 노드는 두지 않았습니다.
`order:43`에 `received`를 한 번 저장한 뒤 양쪽에서 읽었습니다.

Prometheus 3.5.0 두 개가 같은 중계기를 통해 2초마다 수집했습니다.
하나는 기본 규칙과 두 대상 목록을 사용했고 다른 하나에는 역할 규칙도 넣었습니다.
중계기는 수집 레이블을 유지한 채 **응답만** 바꿨습니다. 마지막 중단 시험에서는 중계기를 원래대로 돌려 두었습니다.

| 조작 | a, b | 추가된 경보 |
| --- | --- | --- |
| 원래 연결 | 1, 0 | 없음 |
| A의 응답을 두 번 사용 | 1, 1 | Mismatch |
| B의 응답을 두 번 사용 | 0, 0 | Mismatch |
| B 응답에서 역할 한 줄만 제거 | 1, – | Unverified |
| 두 응답을 맞바꿈 | 0, 1 | Reversed |
| 수집 경로 복원 | 1, 0 | 없음 |
| A의 Valkey 중단 | –, – | Unverified |
| 원래 A 재시작 | 1, 0 | 없음 |

A를 멈추자 `up`은 양쪽 모두 1, `duet_healthy`는 모두 0이었습니다.
두 Prometheus에 각각 `DuetReplicationDegraded`가 두 건씩 떴습니다.
중단 직후와 경보 확인 뒤에 B는 `ROLE`에 `slave`로 답했고 43번도 남아 있었습니다.
원래 A를 다시 켠 뒤 두 서버에서 43번을 읽고 `valkeyduet verify`로 대조했습니다.

호스트마다 279번 검사했고, 두 Prometheus의 결과를 278번 조회했습니다.
[기록](../examples/role-flags.json)의 `confirmed_utc`는 예상한 상태를 두 번 연속 관찰한 때입니다.
알림 수신기는 연결하지 않았습니다. 남아 있는 다른 주문이나 실제 앱의 쓰기 차단 여부는 이 실험으로 알 수 없습니다.

### 투표권을 확인하면 어떻게 다를까요?

etcd와 ClickHouse에서도 표의 처음 여섯 줄을 차례로 시험했습니다. A만 투표권을 가진 상태였고 두 서버는 계속 켜 두었습니다.
중계기에서 어느 쪽 응답을 보낼지만 바꿨습니다. 두 실험 모두 표와 같은 경보가 울렸고, 수집 경로를 복원하자 경보가 사라졌습니다.

| 서버 | 시험 전후에 A와 B에서 확인한 내용 |
| --- | --- |
| etcd 3.7.4 | 각 노드에서 `/duet/orders/43`을 직렬화 가능 읽기로 조회하니 `received`가 나왔습니다. `etcdduet verify`로 클러스터 ID와 해당 경로 아래 키 한 개가 양쪽에서 같은지 확인했습니다. |
| ClickHouse 26.8.61.11 | `role_trial.orders`에 한 행을 넣고 B를 동기화했습니다. 각 노드에서 43번을 조회하니 `received`가 나왔고 `clickduet verify`에서도 한 행이 일치했습니다. |

수집기와 실행 파일은 [Duet Lab `1fdcc25`](https://github.com/fjvbn2003/duet-lab/tree/1fdcc256b02d841dd969f83429944aaec9bb6d17) 기준입니다.
두 규칙 예제에서 수집 대상과 투표권을 가진 호스트에 붙는 `tool` 값만 변경했습니다.
[관측 기록](../examples/voting-roles.json)에 이미지 다이제스트, 도구별 커밋, 규칙 파일의 체크섬과 확인 시각을 남겼습니다.
주문 한 건을 대조했습니다. 다른 데이터의 상태는 알 수 없습니다. 멤버 구성과 쓰기 경로를 유지했으며 장애 전환 시간은 측정하지 않았습니다.
