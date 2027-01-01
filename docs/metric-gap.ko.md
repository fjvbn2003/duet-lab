# 두 서버가 응답하는데 복제 상태가 비어 있습니다

[English](metric-gap.md) · [경보 규칙](../monitoring/rules.yml) · [시험 입력과 기대 결과](../monitoring/rules.test.yml) · [관찰 기록](../examples/metric-gap.json)

두 서버에 모두 `up=1`이 보이고 수집 시각도 몇 초 전입니다. 그런데 A에는 `duet_healthy`가 없고, B에는 `duet_healthy=0`만 보일 뿐 `duet_collector_success`가 없습니다. **아직 어느 쪽의 복제 상태도 판정할 수 없습니다.** 누락된 값을 0으로 채우지 마세요.

![필터 적용 후 A는 상태가, B는 수집 성공 여부가 빠져 두 곳 모두 경보가 떴습니다. 필터 해제 후 B에서만 복제 이상을 확인했습니다.](metric-gap.ko.svg)

## 당직자가 먼저 볼 것

1. Prometheus에서 같은 `job`, `instance`, `tool`, `pair`를 선택합니다. A의 빈칸을 B의 지표로 채우거나 두 서버의 값을 합치면 누락을 놓칠 수 있습니다.
2. 각 서버의 수집 파일, node_exporter의 노출 값, Prometheus에 저장된 값을 차례로 비교합니다. 세 지표가 처음으로 달라지는 지점을 찾습니다. `node_textfile_scrape_error`, 파일 권한, `metric_relabel_configs`의 필터와 레이블 변경을 확인합니다.
3. 빠진 지표가 돌아오면 **두 서버의 다음 검사 결과를 따로** 읽습니다. `duet_healthy=0`이 계속되면 `duet_fault`, 복제 위치, 앱에서 확인한 요청을 대조합니다. [기존 쓰기 경로 격리와 운영자 승인](manual.ko.md) 전까지 쓰기 전환을 보류합니다.

아래 조회는 예제의 두 대상에서 지표 세 가지를 함께 표시합니다. 실제 조사에서는 대시보드의 변환이나 기본값을 거치기 전 값을 보세요.

```promql
{job="duet-nodes",tool="valkeyduet",pair="west",
 __name__=~"duet_sample_timestamp_seconds|duet_collector_success|duet_healthy"}
```

| 수집 성공 | 상태 | 해석할 경보 |
| --- | --- | --- |
| 없음 또는 0과 1 이외의 값 | 어떤 값이든 | `DuetSampleIncomplete`. 수집 결과를 확인합니다. |
| 0 | 어떤 값이든 | `DuetCollectorFailed`. 수집 명령과 권한부터 확인합니다. |
| 1 | 없음 또는 0과 1 이외의 값 | `DuetSampleIncomplete`. 상태 지표의 전달 경로를 확인합니다. |
| 1 | 0 | `DuetReplicationDegraded`. 설정한 검사 중 하나 이상이 실패했습니다. |
| 1 | 1 | 설정한 검사를 통과했습니다. 앱이 받은 성공 응답은 별도로 대조합니다. |

이 표는 최신 복제 검사에 적용됩니다. 시료가 180초보다 오래됐거나 60초 넘게 앞서면 각각 `DuetSampleStale`, `DuetClockSkew`가 맡습니다. 시각이 `NaN`이면 새 규칙이 경고합니다. 시각 지표마저 사라질 때를 대비해 [두 대상의 별도 목록](../monitoring/README.md#watch-both-exporters-independently)을 유지하세요.

`tool="duet-lab"`은 [서명한 앱 기록을 대조](../monitoring/window.ko.md)합니다. 수집 성공 여부는 필요하지만 `duet_healthy`는 원래 내보내지 않습니다. 현재 규칙에서는 고정 목록이 없어도 최신 성공 표본의 예외 건수나 만료 시각이 빠지거나 유효하지 않으면 `DuetWindowAuditIncomplete`가 동작합니다.

## 실제로 관측한 순서

같은 컴퓨터에서 Prometheus 3.5.0 두 프로세스가 동일한 **모의** 대상 A와 B를 2초 간격으로 조회했습니다. 한 프로세스에는 [이전 규칙](https://github.com/fjvbn2003/duet-lab/blob/00dd7cc05d55ce2cf689e717556b234d67bf1194/monitoring/rules.yml)을, 다른 쪽에는 새 규칙을 넣었습니다. 두 쪽 모두 `pair.example.yml`을 읽었습니다. 실제 DB, 고객 요청, 외부 알림 수신기는 사용하지 않았습니다.

- 처음에는 두 대상이 모두 정상입니다. 그 뒤 두 대상에서 복제 이상을 모의하고, 수집 후 필터가 A의 상태와 B의 수집 성공 여부를 하나씩 버리게 했습니다. 목록과 시각은 그대로 들어왔습니다. 이전 규칙에는 경보가 없었습니다. 새 규칙은 A와 B 각각에서 약 157초 뒤 발동했습니다.
- 필터를 해제하고 A만 정상으로 돌렸습니다. 다음 평가에서 새 경보가 해제됐습니다. B의 상태는 계속 0이었습니다. 필터 해제 약 179초 뒤 두 규칙 묶음 모두 B에서 복제 이상을 보고했습니다.

규칙은 1분 간격으로 평가합니다. [조건이 처음 확인된 뒤 2분간 유지](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)돼야 발동합니다. 위 시간은 설정 변경을 시작한 뒤 API에서 `firing`을 처음 읽기까지의 관측값입니다. 알림 전달 시간과 최악의 지연은 이 시험에서 알 수 없습니다.

## 서비스에 연결하지 않고 확인하기

저장소 최상위에서 `promtool`로 실행하세요. RC2에는 이 경보가 없습니다. [규칙과 시험 파일](../monitoring/README.md#load-the-rules)을 같은 커밋에서 가져오세요.

```sh
cd monitoring
promtool check rules rules.yml pair.example.yml
promtool test rules rules.test.yml
```

두 명령 모두 `SUCCESS`를 확인하세요. 시험 중 하나는 A에서 빠진 지표가 상태에서 수집 성공 여부로 바뀌는 상황입니다. [레이블이 모두 일치하는 데이터](https://prometheus.io/docs/prometheus/latest/querying/operators/#logicalset-binary-operators)만 같은 대상으로 취급합니다. 빠진 항목이 바뀌어도 A의 경보 타이머는 유지됩니다. 실제 설정에 반영할 때는 예제의 대상 이름과 포트를 그대로 쓰지 마세요.
