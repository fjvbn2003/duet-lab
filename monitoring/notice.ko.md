# 불일치 경보가 꺼졌는데 B의 값이 없습니다

[English](notice.md) · [네 시점의 값 비교](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Role-notices-KO) · [선택 규칙](notice.example.yml) · [두 VM의 수신 기록](../examples/notice-valkey.json)

`DuetPairRoleMismatch`에 `resolved`가 찍혔습니다. A와 B가 같은 역할을 보고하던 상황은 끝났습니다.
두 값이 서로 달라졌을 수도 있고, 한쪽 값이 사라져 비교가 끝났을 수도 있습니다.

**쓰기 전환을 보류하세요.** 수집 주소가 다른 서버로 이어지는지 확인한 뒤 관리 경로에서 A와 B에 각각 접속하세요.
두 서버가 모두 쓰기를 받을 수 있다면 승인된 절차에 따라 쓰기를 차단하세요. 자동 재시도와 직접 연결도 확인합니다.
[각 서버의 역할과 마지막 요청을 대조하는 순서](roles.ko.md)를 따르세요.

[![불일치 해제 뒤 118.8초가 지나 확인 불가 알림이 도착했다. 검토 요청은 그동안 계속 열려 있었다.](../docs/notice.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Role-notices-KO)

## 당직자가 받은 네 통의 알림

[모의 입력을 보낸 실험](../examples/role-notices.json)의 `with_review` 기록입니다.
A가 주 서버로 지정돼 있습니다. 소문자 a와 b는 수집 대상입니다. 0은 복제본이라는 응답이고, 빈칸(–)은 확인할 수 없다는 뜻입니다.

| 받은 시각 (UTC) | a / b | 알림 | 무엇을 확인할까 |
| --- | --- | --- | --- |
| 16:42:23.5 | 1 / – | `Mismatch` 해제 | 두 주소가 응답했지만 b에 역할 값이 없습니다. |
| 16:44:22.3 | 1 / – | `Unverified` 발생 | b의 수집 결과와 마지막 완료 시각을 확인합니다. |
| 16:46:22.3 | 0 / 1 | `Reversed` 발생 | 두 값의 위치가 바뀌었습니다. 수집 대상과 승인 기록을 대조합니다. |
| 16:48:33.0 | 1 / 0 | `Review` 해제 | 두 값이 원래 위치로 돌아왔습니다. 데이터와 쓰기 경로는 따로 확인합니다. |

표에는 `DuetPairRole` 뒤의 이름만 적었습니다. 시각은 소수 첫째 자리로 반올림했습니다.
첫 두 알림의 간격은 118.799초였습니다. 먼저 발생해 있던 `DuetPairRoleReview`의 시작 시각은 중간에 바뀌지 않았습니다.
진단 경보만 켠 별도 실험(`diagnostics`)에서는 같은 두 알림이 119.957초 간격으로 왔습니다.
두 실험의 입력 시점은 달랐습니다. 이 숫자로 전송 속도를 비교하거나 복구 시간을 예측할 수 없습니다.

## 실제로 A를 중지해 봤습니다

[시험한 빌드](https://github.com/fjvbn2003/duet-lab/commit/0bd45ce46da08d99a8799f6ae7a48fc715bdcc8c)로
KubeVirt VM 두 대에서 Valkey 9.2.2를 실행했습니다. 운영 데이터는 사용하지 않았습니다.
각 VM의 `collect`와 node_exporter 1.13.1에서 읽은 값을 시험용 중계기를 거쳐 Prometheus에 보냈습니다.

1. A에서 주문 43번을 쓰고 두 곳에서 `received`를 읽었습니다. a와 b는 각각 1과 0을 보고했습니다.
2. 두 수집 대상에 A의 응답을 주었습니다. 두 값이 모두 1이 되자 불일치가 발생했습니다. 검토 요청도 도착할 때까지 기다렸습니다. B에 직접 질의한 역할은 여전히 복제본이었습니다.
3. A의 Valkey만 중지하고 수집 경로를 다시 각각의 VM에 연결했습니다. 두 대상의 `up`은 모두 1이었지만 역할 비교에 쓸 수 있는 값은 둘 다 없었습니다.
   불일치 해제 **119.835초 뒤**에 확인 불가 알림이 왔고, 이어서 두 대상의 `DuetReplicationDegraded`가 도착했습니다. 중지 직후와 재기동 직전에 B에서 같은 주문을 읽었습니다.
4. A를 다시 시작하자 값은 1과 0으로 돌아왔고, 그때 같은 검토 요청이 해제됐습니다. B는 계속 복제본이었습니다. 양쪽에서 주문을 다시 읽고 `verify` 결과가 `IDENTICAL`인지 확인했습니다.

[두 VM의 기록](../examples/notice-valkey.json)에서 `observations`는 단계 끝의 관측값입니다. `deliveries`는 각 경보의 수신 기록입니다.
한 번의 웹훅에 두 대상의 알림이 들어갈 수 있습니다. `notified_at`은 수신 시각입니다. 경보가 시작된 시각과 다를 수 있습니다.
실제 당직 채널이나 외부 알림 서비스에는 보내지 않았습니다.

## 시험 환경에 추가하기

이 규칙은 RC2 이후에 추가한 선택 사항입니다. [두 노드 감시 설정](roles.ko.md)을 먼저 확인하세요.
Valkey 외에 etcd와 ClickHouse의 역할 지표도 비교할 수 있습니다. 이 수신 시험은 Valkey로만 했습니다.

1. 저장소의 `monitoring`에서 예제 그대로 검사하세요.

   ```sh
   promtool check rules rules.yml pair.example.yml roles.example.yml notice.example.yml
   promtool test rules rules.test.yml
   ```

2. [대상 두 곳](pair.example.yml)과 [1을 보고할 서버](roles.example.yml)를 지정합니다.
   [notice.example.yml](notice.example.yml) 사본의 `absent` 안에 있는 `job`, `pair`, `tool`, `instance`를 **별도 승인 목록**에서 옮겨 적으세요.
   포트까지 일치해야 합니다. 현재 관측값에서 주 서버를 고르면 뒤바뀐 연결도 정상으로 보일 수 있습니다.
   기록 규칙은 한 번만 읽히게 하고, 쌍마다 네 조건을 모두 갖춘 경보 블록을 하나씩 둡니다.
3. 격리된 Prometheus의 `rule_files`에 네 파일을 각각 한 번씩 등록하세요. `promtool check config prometheus.yml`로 설정을 확인하고 적용합니다.
   예제의 정상 상태에서는 아래 첫 식에 1 한 줄이 나오고 두 번째 식은 비어 있어야 합니다. 기동 직후에는 모든 그룹이 평가될 때까지 기다리세요.

   ```promql
   duet:pair_role_aligned{job="duet-nodes",pair="west",tool="valkeyduet",instance="duet-a.example:9100"}
   ```

   ```promql
   ALERTS{alertname="DuetPairRoleReview",job="duet-nodes",pair="west",tool="valkeyduet"}
   ```

4. 별도 수신처에서 발생과 해제 메시지를 모두 확인하세요. 시험은 Prometheus 3.5.0에서 2초마다 수집하고 1분마다 평가했습니다.
   Alertmanager 0.35.1에서 `group_by`는 `[alertname, job, tool, pair]`, `group_wait`는 1초, `group_interval`은 2초, `repeat_interval`은 1시간으로 설정했습니다.
   웹훅은 로컬에서만 받았고 `send_resolved`를 켰습니다. 각 항목의 `status`와 레이블을 확인하세요. 다른 이름의 경보까지 한꺼번에 닫지 마세요.
5. 되돌릴 때는 새로 추가한 규칙과 시험용 경로만 이전 설정으로 복원하세요. 설정 검사 후 다시 적용하고 기존 대상과 진단 경보가 남았는지 확인하세요.

## 이 경보도 놓치는 경우가 있습니다

- 역할 비교가 가능하고 1이 한 곳에만 있으며 그곳이 지정한 서버일 때 `duet:pair_role_aligned`가 나옵니다. 비교 결과가 90초를 넘으면 사용하지 않습니다.
  예상한 시계열이 없으면 [`absent`](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent)가 값을 냅니다. 지정 기록이 통째로 사라져도 경보 쪽의 네 조건은 남습니다.
- [`for: 2m`](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) 동안 조건이 유지돼야 발생합니다. 짧은 이상은 알림 없이 지나갈 수 있습니다.
  그룹마다 평가 시점이 다르고 수집, 평가, [알림 전달](https://prometheus.io/docs/alerting/latest/configuration/#webhook_config)이 늦을 수 있습니다.
- 이 규칙 파일 자체가 빠지거나 Prometheus나 수신처가 중지되면 아무것도 받지 못할 수 있습니다. 별도 경로에서 규칙 평가 실패와 시험 메시지 수신을 감시하세요.
  기동 직후 또는 대상 이름을 바꿀 때도 일시적으로 경보가 생길 수 있습니다.
- 역할이 맞아도 모든 쓰기가 복제됐다는 보장은 없습니다. 경보를 승격, DNS 변경, 쓰기 재개에 연결하지 마세요. 운영자가 쓰기 차단과 데이터 대조를 마친 뒤 복구를 결정합니다.
