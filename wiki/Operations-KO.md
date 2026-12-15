[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Operations)

## 관측과 운영 도입 기준

### 어떤 신호가 빠졌나요?

[수집기](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/README.md)는 설치한 도구의 읽기 전용 `check --json` 결과를 Prometheus용 파일에 기록합니다. [알림 규칙 10개](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.yml)와 [규칙 시험](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/rules.test.yml)을 함께 검토하세요. 알림은 운영자를 호출하는 용도로 사용합니다. 자동 승격, 재시작, DNS 변경을 연결하지 마세요.

| 신호 | 다음 확인 |
| --- | --- |
| `DuetReplicationDegraded` | 양쪽 역할, 복제 위치와 실제 요청을 대조합니다. |
| `DuetCollectorFailed` | 계정, 실행 파일, 타임아웃과 권한을 점검합니다. 수집 실패만으로 데이터 손실을 추정하지 마세요. |
| `DuetSampleStale`, `DuetSampleMissing`, `DuetClockSkew` | 수집 주기와 시간 동기화, 노드 목록과 exporter 접근을 확인합니다. |
| `DuetWindowExceptions` | 승인한 거래 구간의 누락·변경·결과 미확인 요청을 따로 검토합니다. |

[승인한 구간 검사](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/window.ko.md) · [SeaweedFS 파일 전수 검사](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/tree.ko.md)

### 폐쇄망으로 서비스 이미지 반입하기

각 사이트의 허용 목록에 이미지 출처, 승인한 플랫폼별 다이제스트, 이미지 설정 ID, 순서대로 나열한 레이어 DiffID를 기록하세요. 신뢰하는 환경에서 [Podman으로 저장](https://docs.podman.io/en/latest/markdown/podman-save.1.html)하고, 반입 파일의 해시를 독립된 경로로 전달합니다. 수신자는 해시를 확인한 뒤 격리된 빈 저장소에 [불러옵니다](https://docs.podman.io/en/latest/markdown/podman-load.1.html). 형식 변환으로 매니페스트 해시가 바뀔 수 있습니다. 원래의 승인 기록을 유지하고, 설정 ID·OS·아키텍처·[레이어 순서](https://github.com/opencontainers/image-spec/blob/main/config.md#layer-diffid)를 별도로 대조하세요. 일치하지 않으면 실행을 멈춥니다.

### 실제 서비스의 도입 기준

- 허용할 데이터 손실량(RPO)과 복구 시간(RTO)을 업무 단위로 정하고 최대 부하와 실제 디스크 용량에서 복구까지 측정합니다.
- 두 서비스 노드가 같은 장애 원인에 영향을 받는지 확인합니다. 접근 권한, 인증서 교체, 독립된 차단 수단과 재기동 금지를 시험합니다.
- 이전 시점의 백업을 별도 보관하고 승인한 요청 목록과 대조합니다. 전환을 거부해야 하는 경우도 훈련합니다.
- 새 엔진 버전마다 해당 빌드와 설정으로 복제, 중단, 복원, 재시도를 검증한 뒤 변경을 승인합니다. 공개 실험의 결과만으로 무손실이나 SLA를 약속할 수 없습니다.

---

[누락·중복·불확실한 요청](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data-KO) · [우리 팀에서 도입 시험하기](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO)
