# 버전 표시가 같은 도구 구별하기

[English](identify.md) · [세 폴더 비교하기](https://fjvbn2003.github.io/duet-lab/identify.html?lang=ko) · [ZIP 검증](release.ko.md) · [설치와 롤백](deployment.ko.md)

당직 교대 때 `pgduet 0.1.0`이 든 폴더를 받았습니다. 실행 파일과 SQL은 RC2로 되돌렸다고 합니다.
그런데 `lib/serve.py`가 남아 있습니다. 이 폴더에 **어느 시험 기록을 적용할 수 있을까요?**

![Lab에서 두 파일만 되돌린 가운데 폴더에는 lib/serve.py가 남아 있습니다. 새 폴더에 푼 RC2와 대조하세요.](identify.ko.svg)

가운데 폴더는 네 기록 어디에도 일치하지 않습니다. 기존 파일은 보존하세요.
검증한 ZIP을 빈 폴더에 풀고 다시 확인합니다. 오른쪽 폴더는 RC1·RC2 양쪽의 pgduet과 같습니다.

## 갖고 있는 사본 확인하기

Linux나 macOS에서 Python 3.9 이상을 사용하세요. `identify`가 들어 있는 **신뢰할 수 있는 Duet Lab 소스 폴더**에서 실행합니다.
RC1·RC2에 포함된 Lab에는 이 명령이 없습니다. 출처가 불분명한 사본 안에서 검사기를 실행하지 마세요.

`../pgduet/bin/pgduet`이 있다면 이렇게 확인합니다. 이 명령은 `sql/pgduet.sql`과 `lib/serve.py`도 확인합니다.

```sh
python3 -B duet-lab identify pgduet ../pgduet --expect rc2 --lang ko
```

가운데 폴더에서 출력되는 내용 중 일부입니다. 종료값은 `1`입니다.

```text
pgduet       일치하는 기록 없음
   rc2 · lib/serve.py (추가)
공통 기록 없음
rc2 불일치
```

`../Duet/pgduet/bin/pgduet`처럼 도구별 폴더가 12개라면 `--checkouts`를 붙입니다.
**RC1과 RC2를 가르는 실행 파일은 clickduet, etcdduet, valkeyduet 세 개입니다.** 나머지 아홉 도구는 두 기록에 모두 일치합니다.

```sh
python3 -B duet-lab identify all ../Duet --checkouts --lang ko
```

도구 12개가 `../clients/bin/`에 모여 있다면 `../clients`가 검사할 폴더입니다.
아래 예는 이 Lab이 선택한 파일과 모두 일치해야 성공합니다.

```sh
python3 -B duet-lab identify all ../clients --expect lab --json
```

## 결과 읽기

| 종료값 | 뜻 | 다음 확인 |
| --- | --- | --- |
| `0` | 선택한 도구 모두에 공통 기록이 있습니다. `--expect`로 기준을 정했다면 그 기준도 충족합니다. | 일치한 파일 범위, 경고, 반입 기록을 확인합니다. |
| `1` | 파일이 다르거나 빠져 있습니다. 도구마다 기록은 있지만 공통 기록이 없거나, 지정한 기준과 다를 수도 있습니다. | 폴더 구조와 도구별 차이를 확인합니다. 일부만 맞은 폴더를 그대로 배포하지 마세요. |
| `2` | 인자, 시험 기록 또는 읽기 오류로 검사를 마치지 못했습니다. | 표준 오류를 확인하세요. 결과 JSON이 없습니다. |

`--json`에서 `matches`는 공통 기록 목록입니다. `tools.pgduet.matches`의 커밋은 **시험 때 사용한 소스**입니다. 파일만으로 사본이 어느 커밋에서 왔는지는 알 수 없습니다.
`files`는 파일별 SHA-256을 담고, 없는 파일은 `null`입니다. `differences`에는 기준별로 다른 경로가 나옵니다.
`--expect`를 생략하면 `expected`와 `matches_expected`는 `null`입니다.

| 기준 | 대조하는 기록 |
| --- | --- |
| `rc1` | [첫 사전 릴리스의 시험 기록](../examples/fieldwork.json)과 [엔진별 파일](../engines.lock.json) |
| `rc2` | [두 번째 사전 릴리스의 파일 목록](../examples/rc2/clients.lock.json) |
| `lab` | [지금 명령을 실행한 Lab의 파일 목록](../clients.lock.json). 비교할 때 Lab 커밋도 함께 적어 두세요. |
| `2027-01-01` | [Ubuntu 두 대에서 별도로 시험한 도구](../examples/client-checks/2027-01-01/index.json). 배포 기준을 바꾸지 않습니다. |

**S3 경고** · `warnings`에 `s3_metadata`가 있으면 RC1·RC2의 실행 파일과 내용이 같습니다. 종료값이 `0`이어도 `x-amz-missing-meta`가 있는 객체를 복사할 수 있습니다.
복구 전에 [원래 보관한 마감 기록과 업무 원장](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)을 대조하세요.

## 무엇까지 확인했나요?

- 검사기는 지정된 경로만 두 번 읽습니다. 클라이언트를 실행하거나 네트워크에 접속하지 않습니다. 파일당 최대 1 MiB입니다. 다른 파일, 실행 권한, 서버 버전, 실제 데이터는 검사하지 않습니다.
- 신뢰하는 상위 폴더 아래에 작업 중인 프로세스가 없는 사본을 준비하세요. 지정한 폴더와 검사 경로에는 심볼릭 링크를 사용할 수 없습니다. 두 번 읽어도 동시 변경을 모두 알아낼 수는 없습니다.
- [브라우저 대조](identify.html?lang=ko)는 선택한 실행 파일 하나만 읽습니다. `docs/identify.html`을 인터넷 없이 열어도 됩니다. 링크를 누르면 해당 시험의 소스를 GitHub에서 볼 수 있습니다.
- 파일이 같아도 설치 승인, 서버 상태, 쓰기 전환 여부를 판단할 수 없습니다. [빌드 출처](release.ko.md)와 [두 호스트의 설치 기록](deployment.ko.md)을 따로 확인하세요. 두 노드를 유지하고 기존 쓰기 경로를 격리한 뒤 운영자가 데이터를 대조하고 복구를 결정합니다.
