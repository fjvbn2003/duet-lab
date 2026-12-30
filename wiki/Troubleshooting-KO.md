[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting)

## 실패한 단계부터 확인하기

**쓰기를 요청한 뒤 오류가 나면 요청 ID를 보존하세요.** 시간 초과만 보고 같은 주문을 새 번호로 만들면 중복 처리될 수 있습니다. [두 요청의 결과를 비교](https://fjvbn2003.github.io/duet-lab/orders.html?case=new_id_new_order&lang=ko)하세요.

### 오프라인 실습의 CLI 오류 해결하기

**`unrecognized arguments: --evidence .`** 가 표시되면 명령과 배포본의 버전을 대조하세요.
RC1에는 이 옵션이 없습니다. [RC1 지침](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.ko.md)을 쓰거나
[RC2 ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)을 새 폴더에 풀어 시작합니다.
두 버전의 파일을 섞지 마세요.

| 증상 | 먼저 할 일 |
| --- | --- |
| GitHub CLI가 `gh auth login`을 요청함 | [ZIP 한 개 검증](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)에는 `duet-build.sigstore.json`도 받아 `--bundle`이 있는 명령을 쓰세요. 신뢰 루트를 받으려면 인터넷 연결이 필요합니다. |
| `Source code`를 받았는데 `duet-tools.tar`가 없음 | [배포 파일](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) 중 `Duet-offline.zip`을 검증하고 통째로 푸세요. |
| ZIP 크기가 다르거나 SHA-256 불일치 | 실행을 중단하고 다운로드가 완료됐는지, 다른 버전이나 소스 압축 파일을 선택했는지 확인하세요. 이름을 바꿔도 해시는 달라지지 않습니다. |
| 두 노드 시험 기록이 일치하지 않음 | [첫 실습](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)은 압축을 푼 `Duet` 폴더에서 시작합니다. `--evidence .`의 점이 가리키는 폴더에 `SOURCES.txt`와 `duet-tools.tar`가 있어야 합니다. 폴더가 맞다면 실행을 중단하고 출처와 파일 해시를 다시 확인하세요. |

### 로컬 의존성 확인하기

검증한 ZIP을 풀고 `Duet/duet-lab`에서 실행합니다. 이 예시는 로컬 파일과 SQLite 환경만 확인합니다.

```sh
python3 -B duet-lab doctor --tool sqliteduet --json --lang ko
```

| 증상 | 확인 방법 |
| --- | --- |
| `missing`에 `duet-tools.tar`가 나옴 | Lab과 함께 온 `../duet-tools.tar`의 존재, 길이와 [검토한 해시](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.ko.md)를 확인합니다. 파일이 없을 때, 잘렸을 때, 내용이 바뀌었을 때 모두 종료 코드 1이 나옵니다. |
| `ready`가 `true`인데 원격 연결이 안 됨 | `scope`는 `local_only`입니다. 서버 주소, 접속 권한, TLS와 복제 상태는 [별도 확인](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)이 필요합니다. |
| `deploy switch` 후에도 도구 선택이 그대로임 | 출력한 계획만 확인했는지, `--apply`까지 실행했는지 구분합니다. [현재 상태와 승인한 경로](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO)를 다시 읽으세요. 다른 사람이 먼저 적용했다면 새 계획부터 검토합니다. |
| S3용 Quadlet 생성 시 `plain absolute paths`가 나옴 | Python과 `weedduet`의 실제 절대 경로에 공백이나 `%` 등이 있는지 확인합니다. 고정된 설치 경로를 준비한 뒤 정책과 생성된 유닛을 검토하세요. |

### `etcdduet up on A failed`가 나왔습니다

`duet-lab run etcd`와 `duet-lab restore etcd`의 기동 오류입니다. A는 투표권이 있는 멤버이고 B는 복제본을 받는 learner입니다. 이 단계에서는 두 노드의 연결을 끊는 시험을 아직 시작하지 않았습니다.

| 마지막 문구 | 확인할 일 |
| --- | --- |
| `container launch unconfirmed` | Docker의 응답이 사라져도 컨테이너가 만들어질 수 있습니다. 처음에 표시된 시험 이름으로 남은 자원을 확인하세요. |
| `bootstrap failed` | A가 외부에 열리기 전에 새 클러스터를 준비하다 실패했습니다. 시험 호스트의 Docker와 로컬 저장 공간을 확인하세요. |
| `learner join failed` 또는 `learner catch-up unconfirmed` | B가 참여하거나 따라잡는 단계에서 멈췄습니다. 이 메시지로는 A에 마지막으로 쓴 값이 B에 있는지 알 수 없습니다. |
| `Cleanup incomplete` | 이름과 ID가 처음 표시된 시험에 속하는지 확인할 때까지 지우거나 다시 실행하지 마세요. |

다음 명령은 목록만 읽습니다. `duet-lab-` 뒤 16자리는 처음 출력된 값으로 바꾸세요. 예전 버전에서 `etcdduet up failed (exit 1)`만 보이면 어느 노드에서 멈췄는지 알 수 없습니다.

```sh
run=duet-lab-0000000000000000
docker container ls --all --no-trunc --filter "name=$run-"
docker volume ls --filter "label=io.github.fjvbn2003.duet-lab=$run"
docker network ls --filter "label=io.github.fjvbn2003.duet-lab=$run"
```

`-a-init`은 네트워크에 연결하지 않는 임시 컨테이너입니다. 이름이 같아도 이미지, 실행 명령, 설정 폴더, 해당 시험의 데이터 볼륨과 라벨을 확인할 수 없으면 Lab이 지우지 않습니다. 문의할 때는 실행한 버전과 짧은 오류 문구만 남기세요. 설정 파일, 키와 컨테이너 검사 결과 전체는 공개하지 마세요.

### 백업과 장애 시험을 실행한 뒤

**SQLite 영수증이 거부됩니다.** [두 서버 실습](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)의 세 번째 단계에서만 의도한 오류입니다. 그 외에는 양쪽의 페어 이름, 인증 키 선택, B에 보관한 요청 번호, 시계와 허용 기간을 확인하세요. 검사를 끄거나 이전 요청 번호를 재사용하지 마세요.

### SeaweedFS 연결이 돌아왔는데 파일 수가 다를 때

`check`의 정상 응답은 복제 확인용 파일이 최근에 도착했다는 뜻입니다. **파일이 100건 모두 도착했다고 판단하기에는 부족합니다.** 한 단절 시험에서는 연결을 복구하고 120초를 기다린 뒤에도 A에 72건, B에 100건이 있었습니다. 이때 B를 초기화하면 유일한 사본 28건을 잃을 수 있어 시험을 중단했습니다.

별도 실험에서는 A가 변경 목록은 받지만 B의 파일 본문을 가져올 수 없게 했습니다. [3.85의 해당 코드](https://github.com/seaweedfs/seaweedfs/blob/7d7e06681dd40b3fd48be7d66b179ecdb31218e8/weed/replication/sink/filersink/filer_sink.go#L129-L135)는 복사 오류를 경고로 기록하고 반환합니다. 본문 전송을 복구한 뒤에도 A에는 28건이 없었습니다. 하트비트가 정상인 동안 [독립된 장부와 비교](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/tree.ko.md)한 결과는 `tree_different`와 `duet_weedduet_tree_verified 0`이었습니다. 이 실험에서 처음 단절 시험의 원인까지 확인한 것은 아닙니다.

1. 양쪽의 쓰기와 동기화를 중지하고 원본과 로그를 양쪽 모두 보존합니다. 로그에서 `replicate entry chunks`를 찾습니다. 한쪽에만 있는 파일은 의도적으로 삭제한 것일 수도 있습니다.
2. 쓰기가 끝난 경로를 독립 장부의 경로·크기·해시와 대조합니다. 양쪽에서 모두 사라졌거나 같은 이름의 내용이 다르면 복사를 중단하고 별도 백업을 확인합니다.
3. [`restore-missing` 절차](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/docs/operations.md)에 따라 복사 방향과 개수, 바이트 한도를 검토합니다. 실험에서는 27건 한도에서 0건을 복사했고, B에서 A로 28건을 복사하는 모의 승인 절차를 거친 뒤 양쪽에서 100건을 확인했습니다. 이 숫자를 운영 환경의 한도로 사용하지 마세요.
4. 동기화를 재개한 뒤 양쪽 데이터를 다시 읽습니다. [쓰기 재개](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)는 별도 판단입니다.

**격리 환경에서 재현하기** · 사전 릴리스 이후에 [28개 파일 누락 실습](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md)을 추가했습니다. 해당 커밋의 `make partial`은 복사 전 미리보기에서 멈추고, `make partial-restore`는 새 시험 환경에서 합성 파일만 복원합니다. 두 명령은 `v0.1.0-rc.1` ZIP에 들어 있지 않습니다. `bin/weedduet`은 배포본과 동일합니다.

### SeaweedFS 기본 복제와 비교할 때

**SeaweedFS `make compare`가 `Both copies of base.bin matched` 뒤에 멈춥니다.** [이 시험 코드](https://github.com/fjvbn2003/weedduet/blob/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081/test/compare_volumes.py)는 단일 클러스터의 `001` 복제와 독립된 두 사이트를 비교합니다. 처음 나오는 파일 일치 메시지는 기존 파일 한 개만 확인한 결과입니다.

지연을 준 임시 디스크에서 3.85가 [처음 만드는 볼륨 6개](https://github.com/seaweedfs/seaweedfs/blob/3.85/weed/topology/volume_growth.go#L50-L56) 중 하나만 쓰기 가능한 순간을 관찰했습니다. 다른 실험에서는 B를 내린 뒤 새 쓰기가 45초 안에 끝나지 않았습니다. 볼륨 여섯 개가 양쪽에 등록된 뒤 B를 내리는 조건으로 세 번 시험했을 때는 기존 파일을 읽었고, 복제할 수 없다는 HTTP 500 응답을 받은 뒤 새 경로가 없음을 확인했습니다. 이 시간은 다른 환경의 상한이 아닙니다.

- 시간 초과, 임의의 500 응답, 연결 오류만으로 새 쓰기가 거부됐다고 판정하지 마세요. 실제 서비스 노드를 내려서 재현하지 마세요.
- 파일 목록과 데이터를 [별도 기록과 대조](https://github.com/fjvbn2003/duet-lab/blob/main/monitoring/tree.ko.md)하고 쓰기 경로를 격리합니다. 복구 여부는 [운영자가 판단](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions-KO)합니다.

### 문제를 공유할 때

프로젝트와 커밋, OS와 런타임 버전, 테스트한 단계, 예상한 결과와 실제 종료 코드를 [이슈](https://github.com/fjvbn2003/duet-lab/issues)에 적으세요. 공개 가능한 최소 재현만 사용합니다. 키, 접속 문자열, 영수증 원문, 고객 데이터와 내부 주소는 제외하세요. [보안 문제는 비공개로 신고](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md)하세요.

---

[우리 팀에서 도입 시험하기](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO) · [첫 기여와 브랜치 전략](https://github.com/fjvbn2003/duet-lab/wiki/Contributing-KO)
