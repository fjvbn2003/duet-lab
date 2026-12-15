# NATS 미러 둘 다 지연이 0인데 왜 한쪽에만 2번이 남았을까요?

[English](mirrors.md) · [12개 도구 비교](compare.ko.md#natsduet) · [직접 비교](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=ko)

**2번은 B가 멈추기 전에 이미 도착했습니다.** 4번은 B가 멈춘 동안에
발행되고 삭제됐습니다. 똑같이 마지막 순번 6에 도달한 미러 두 개에서도
실제로 읽을 수 있는 메시지가 달랐습니다.

| 스트림 | 확인한 순번 | 미러가 보고한 지연 |
| --- | --- | --- |
| A의 원본 | 1, 3, 5, 6 | 해당 없음 |
| B의 기존 미러 | 1, 2, 3, 5, 6 | 0 |
| B에서 재시작 후 만든 새 미러 | 1, 3, 5, 6 | 0 |
| B의 수동 복사본 | 1, 2, 3 | 해당 없음 |

[JetStream 미러는 보존 정책을 독립적으로 적용합니다.](https://docs.nats.io/learn/jetstream/mirrors-and-sources)
실시간 복제와 자동 추격이 필요하면 미러를 먼저 검토하세요. 이전에 도착한 2번이 남아서
복구에 유리할 수 있습니다. 반대로 원본에서 지운 자료가 사본에서도 사라져야 한다면
각 저장소의 삭제를 별도로 확인해야 합니다. [지연 값 `StreamSourceInfo.Lag`](https://github.com/nats-io/nats-server/blob/v2.15.3/server/stream.go)만으로는
이 두 요구를 판단할 수 없습니다.

[natsduet](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/README.ko.md)은
순번이 1부터 이어지는 작은 스트림을 운영자가 검토해서 옮길 때 쓸 수 있습니다.
이 실험에서 이전 승인분 3건을 그대로 유지한 대가는 5번과 6번도 가져오지 못한 것입니다.
삭제나 만료가 정상인 운영 스트림에는 이 제약이 맞지 않을 수 있습니다.

## 재현 절차

1. NATS 2.15.3 서버 두 대에 각각 JetStream 도메인을 하나씩 둡니다.
   각 스트림은 파일 저장소, 복제본 1개, `limits` 보존 방식을 사용합니다.
   [리프 노드 연결](https://docs.nats.io/learn/topologies/leaf-nodes)은 B의 미러 전용 계정에만 둡니다.
   양방향으로 `orders.>`의 직접 전달을 차단합니다. B의 수동 복사본은 다른 계정에 둡니다.
2. A에 1~3번을 발행해 응답을 확인합니다. B의 기존 미러에서 세 건을 모두 읽고,
   승인 전 수동 복사본이 비었는지 확인합니다. 그다음 계획을 승인해 3건을 복사하고 검증합니다.
3. B의 디스크를 남기고 서버 프로세스를 중지합니다. A에서 4번과 5번의 응답을 받고
   2번과 4번을 삭제한 뒤 6번의 응답을 받습니다.
4. B를 재시작합니다. 기존 미러가 6번까지 도달한 다음 같은 서버에 새 미러를 만듭니다.
   각 순번을 직접 조회해 제목(`subject`)과 본문을 확인하고 개수를 대조합니다.
   그 뒤에 미러 두 개의 지연을 읽습니다. 두 서버가 모두 응답해도 `natsduet check`는
   `source_invalid`를 보고합니다. 새 계획과 이전 승인을 사용한 복사를 모두 거부합니다.
5. A를 중지한 뒤 B에서 세 스트림을 다시 읽습니다. 1~3번을 복사할 때 보관한
   해시로 수동 복사본을 검증합니다. 이 결과는 4~6번의 처리 여부나 소비자 위치를 보증하지 않습니다.

```sh
# 서버나 네트워크 없이 아래의 세 기록을 확인합니다.
python3 -m duet_lab.nats_control

# 전용 실험 환경에서 로컬 Docker 서버 두 개를 만들고 제거합니다.
python3 -m duet_lab.nats_control --record new-mirrors.json
```

실제 실행은 [실험 코드](../duet_lab/nats_control.py)에 고정한 이미지와 클라이언트 바이트를 사용합니다.
로컬 Docker 소켓과 새 출력 경로가 필요합니다. 임시 자격 증명과 루프백 포트만 사용하며
운영 주소나 계정을 받지 않습니다. 오프라인 실험은 이미지를 미리 내려받고
[검토한 도구 묶음](bundle.ko.md)을 푼 뒤 `--bundle-dir DIR --expect-sha256 SHA256`을 추가하세요.

## 세 환경에서 확인한 범위

[macOS와 Docker](../examples/mirrors.json), [Ubuntu와 Docker](../examples/mirrors.linux.json),
[서로 다른 물리 호스트의 Rocky Linux VM 두 대와 rootless Podman](../examples/mirrors.guests.json)에서
표의 결과가 같았습니다. VM에서는 같은 시험 순서를 사용하되 네트워크를 WireGuard로,
클라이언트 연결을 SSH 터널로 구성했습니다. 위의 로컬 명령은 Docker 브리지 실험만 실행합니다.

B의 디스크 손실, 서버 강제 종료, 소비자 재처리, 다른 보존 정책, 처리량은 이 실험의 범위 밖입니다.
쓰기 전환은 없었습니다. 실제 복구에는 발행자가 별도로 보관한 요청과 삭제 기록을 대조하고
소비자별 처리 상태를 확인하세요. [수신 확인 기록 검토](signed-window.ko.md)도 참고하세요.
