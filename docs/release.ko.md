# 오프라인 배포본 검증하기

[English](release.md) · [처음 사용하기](deployment.ko.md) · [도구만 만들기](bundle.ko.md) · [기여 안내](../CONTRIBUTING.ko.md)

**HAProxy를 쓴다면** RC2에는 `examples/routing/haproxy.cfg`가 없습니다.
이후 소스 묶음은 버전별로 다릅니다. `approval.lua`가 필요한 예제와
시험 전용 `test/routing-automatic.cfg`를 [구분하세요](deployment.ko.md#haproxy-설정은-따로-확인하세요).

## S3 사본으로 복구할 때

RC1과 RC2에 든 `s3duet`은 서버가 `x-amz-missing-meta`로 누락을 알려도 객체를 복사할 수 있습니다.
[청구서 43번](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)에는 금액 700이 남았지만 메타데이터에 적은 매장 번호가 빠졌습니다.
이 현상은 모의 HTTP 응답으로 재현했습니다. 이 페이지의 SQLite 복원 실습에는 S3를 쓰지 않습니다.

**복사하거나 다시 시도하기 전에 멈추세요.** 처음 승인한 `standby_sha256`과 별도로 보관한 업무 기록을 찾으세요.
의심되는 사본으로 기준을 다시 만들면 누락이 가려집니다.

| 수정본으로 같은 B를 확인한 결과 | 확인한 범위 |
| --- | --- |
| `verified=true` | 기준과 일치했습니다. 기준을 만들 때부터 번호가 빠져 있었습니다. |
| `verified=false` | 누락 전에 보관한 기준과 달랐습니다. |
| 응답이 불완전해 JSON 없이 종료 | 대조가 끝나지 않았습니다. 복사 후 재검사에서 멈췄다면 B에 이미 객체가 있을 수 있습니다. |

[수정한 클라이언트](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2)도 사라진 번호를 복원할 수는 없습니다.
A의 쓰기 차단과 원장 대조가 끝날 때까지 두 노드를 유지하고 전환을 보류하세요.

## 서명 구간 경보를 교체할 때

RC1과 RC2의 `DuetWindowAuditIncomplete`는 고정 목록에 있는 대상만 확인합니다.
새 규칙은 [성공 표본의 건수와 만료 시각](../monitoring/window.ko.md)도 검사하고
수집 성공 지표의 라벨로 알림을 보냅니다. 목록에만 둔 라벨로 알림을 분류하거나
끄고 있다면 시험 환경에서 경로를 먼저 확인하세요. 이전 설정과 규칙 묶음을
보관하고, 같은 커밋의 `monitoring/`에서 `promtool test rules rules.test.yml`을
실행합니다. 되돌릴 때도 규칙과 알림 설정을 함께 복원하세요. 이전 규칙을
쓰는 동안에는 원본 표본의 건수와 시각을 직접 확인합니다.

## 무엇을 받아야 할까요?

| 릴리스 파일 | 내용 | 첫 단계 |
|---|---|---|
| `Duet-offline.zip` | 한·영 시작 화면, 여섯 실습 화면, 도구 12개, Lab과 도구별 소스·라이선스, 시험 기록 | 검증한 뒤 `Duet/START.html` 열기 |
| `duet-tools.tar` | ZIP에 들어 있는 것과 동일한 도구 12개 및 pgduet SQL | 승인된 같은 버전의 Lab에서 `bundle verify` 실행 |
| `Duet-offline.cdx.json` | ZIP의 파일별 해시, 13개 저장소와 ZIP 안의 tar 구성 | 반입 전 소스와 라이선스 검토 |
| `duet-tools.cdx.json` | 설치용 tar 안의 클라이언트 12개, SQL과 부속 파일 | 배포할 도구 목록 대조 |
| `duet-build.sigstore.json` | 배포본 두 개와 구성 목록 두 개의 서명된 빌드 출처 증명 | 로그인 없이 ZIP 검증 또는 폐쇄망 검증 준비 |
| `SHA256SUMS` | 위 네 파일의 해시 | 별도 승인 기록과 비교 |

[GitHub 릴리스](https://github.com/fjvbn2003/duet-lab/releases)에서 직접 내려받을 수 있습니다. `Source code`는 Lab만 담고 있습니다. 서비스 이미지, DB와 인증 정보는 배포하지 않습니다. 사전 릴리스는 평가용입니다. 두 노드 장애 복구에는 운영자 판단과 별도로 검증한 백업이 필요합니다.

## RC2 실습 묶음

[다운로드와 로컬 파일 대조](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko) · [v0.1.0-rc.2 릴리스 안내](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) · [RC1에서 두 노드 교체 시험](../examples/upgrade-rc1.json)

| 대조할 값 | 승인 전에 확인할 내용 |
| --- | --- |
| Lab 커밋 | `a9ebd019edb9437c608f5c020348ce8ecbb5b483` |
| `Duet-offline.zip` | 10,850,020바이트 |
| ZIP SHA-256 | `f5b8e68e8b069fb6ad26aea69864a7309596a5ae66c68e449dbf6436ba6be5a1` |

브라우저에서 비교할 때 ZIP을 전송하거나 보관하지 않습니다. 현재 배포한 파일과 같은지 확인한 뒤,
실행 전에 [빌드 출처를 따로 검증](#출처와-파일-확인)하세요. `main`을 새로 빌드한 ZIP은 해시가 다를 수 있습니다.
`duet-build.sigstore.json`은 파일 네 개를 함께 증명하는 자료입니다. 인터넷이 차단된 환경은
[릴리스의 오프라인 검증 절차](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)에 따라 최신 신뢰 루트를 별도 경로로 준비하세요.

[RC2 클라이언트 12개](https://github.com/fjvbn2003/duet-lab/blob/a9ebd019edb9437c608f5c020348ce8ecbb5b483/clients.lock.json)를 기록과 대조합니다.
Valkey, ClickHouse, etcd는 만료 확인에 필요한 시계를 읽을 수 없으면 쓰기 중단을 유지합니다.
다른 도구 9개의 실행 파일과 PostgreSQL SQL은 RC1과 같습니다.
`doctor --evidence`는 과거 시험 자료를 확인합니다. 실제 요청이 보존됐는지는 복원해서 확인하세요.
아래 ClickHouse 정지 순서와 SeaweedFS 파일 대조는 RC2에서도 지키세요.

### etcd 3.7.4 수동 전환이 시간 초과로 멈췄을 때

**두 노드와 데이터 디렉터리를 모두 보존하세요.** 계획한 `switch` 시험에서 30초 안에
리더 이전을 확인하지 못했습니다. A가 여전히 리더였고 B도 투표자였습니다.
양쪽 리비전은 382로 같았지만 상태는 `DEGRADED`였습니다.
[투표자 두 명은 모두 있어야](https://etcd.io/docs/v3.7/faq/) 쓰기 정족수를 채웁니다.

1. 자동 재시도와 앱 쓰기를 멈추세요. 한쪽을 재시작하거나 제거하지 마세요.
2. 양쪽 `etcdduet status`에서 `TWO VOTING MEMBERS`가 표시되는지 확인하세요.
   두 멤버의 ID와 역할, 리더, Raft 임기와 경보를 대조하세요. 하나라도 확인할 수 없으면 중단하세요.
3. [수동 전환 점검 절차](https://github.com/fjvbn2003/etcdduet/blob/0366a1cb30448d3f4a1a0359a5b15831416ff558/docs/operations.ko.md#수동-전환-중-응답이-끊긴-경우)를 따라 운영자가 전환할 노드를 명시적으로 결정하세요.
   두 서버가 정상적으로 통신하고 합류와 검증을 마쳤는지 확인한 후 성공 응답을 받은 쓰기를 대조하세요.

별도 시험에서 요청을 보내기 전에 중단하자 두 노드의 `check`에 `invalid_roles`가 표시됐습니다.
요청을 전달하고 응답만 누락한 경우에는 두 노드가 새 리더와 같은 임기를 확인해 이전을 마쳤습니다.
오류 메시지만으로 어느 상황인지 판단할 수 없습니다.

## RC1 현장 주의사항

[평가판](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.1)의 [도구별 커밋](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/examples/fieldwork.json)은
고정돼 있습니다. 개별 저장소의 새 예시를 쓰기 전에 `SOURCES.txt`와 대조하고
검증한 묶음 전체를 보존하세요. 도구 하나를 교체해도 기존 검증값이 맞지 않습니다.

- **Valkey·ClickHouse·etcd** 실습은 RC1에서 Python 3.9 이상을 사용하세요.
  세 도구의 승격 절차가 호출하는 [`clock_gettime_ns`](https://docs.python.org/3.12/library/time.html#time.clock_gettime_ns)는
  Python 3.6에 없습니다. 시계 오류가 나면 쓰기 차단을 유지하세요.
  승인 검사를 우회하거나 이전 계획을 재사용하지 마세요.
- **ClickHouse rootless Quadlet**의 경우 RC1 복구 문서에서 두 유닛을 한 번에
  멈추라는 내용을 정정합니다. 접속 차단 후 서버만 먼저 멈추고 정상 종료를
  확인한 뒤 Keeper를 멈추세요. Rocky Linux에서 일괄 정지했을 때 B의 서버가
  [상태 137로 종료](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/test/results/operations.md#stopping-the-server-first)됐습니다.
  유닛이 실패하면 접속 차단을 유지하고 로그를 조사하세요.
  [Ubuntu 24.04 시험](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/test/results/operations.md#ubuntu-2404)에서는 VM 한 대에 두 노드를 띄우고
  서버와 Keeper를 함께 재시작하자 각 서버가 60초 후 강제 종료됐습니다. 재시작 후 실행 중으로 표시돼도
  이전 종료 상태를 확인하세요. 처음에는 두 호스트에서 [Podman 네트워크 DNS](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/docs/operations.ko.md#podman-네트워크-점검)도
  점검하세요.
  [정지 순서와 점검 방법](https://github.com/fjvbn2003/clickduet/blob/c819218db74cf5541964f345a2eeb294c9bbe727/docs/operations.ko.md#quadlet-계획-정지)의
  예제 스크립트는 RC1과 별도로 제공됩니다.
- **SeaweedFS 3.85**에서 확인용 파일이 양쪽에 도착해도 누락이 남을 수 있습니다.
  [한 시험](https://github.com/fjvbn2003/weedduet/blob/17c0801a7332d27d4a3fe12bf3453699bfd77932/test/results/partial-transfer.md)에서 120초가 지나도 A에는 100개 중 72개만 있었습니다.
  두 사본을 보존하고, 복구나 삭제 전에 성공 응답을 받은 업로드 목록과 실제
  내용을 대조하세요.

이 기록은 장애 전환을 승인하지 않습니다. 서비스 노드는 두 대를 유지하고
운영자가 격리, 성공 응답을 받은 쓰기와 복구 결과를 확인해야 합니다.

## RC1 ZIP에서 확인한 범위

`demo`는 매번 새 예제 데이터를 만듭니다. 첫 복원 결과에는 주문 42만 있습니다.
더 최신 상태를 요청하면 그 백업을 거부해야 합니다. 다시 백업한 뒤 주문 42와
43이 모두 복원되는지 확인하세요.

| 환경 | 시험한 Python 버전 | 자동 검사 범위 |
| --- | --- | --- |
| macOS | 3.9.6, 3.12.14, 3.14.7 | 문서 네 종류의 한·영 안내로 24회 실행했습니다. 경로에 한글과 공백을 넣었습니다. 활성화 후 `--from none`으로 다시 전환하자 요청이 거부되고 사용 중인 버전은 그대로 유지됐습니다. |
| Linux ARM64 | 3.9.25, 3.12.16, 3.14.11 | 일반 사용자 권한으로 6회 실행했습니다. 각 환경에서 741개 파일을 확인하고 소스를 읽기 전용으로 설정한 뒤 외부 통신 없이 한·영 실습을 진행했습니다. |

미리 준비한 환경에서 임시 SQLite 데이터를 복원한 기록입니다.
처음 사용하는 사람의 설치 시간이나 실제 서비스의 복구 시간을 측정하지 않았습니다.

## 출처와 파일 확인

### 로그인 없이 ZIP 한 개 검증하기

새 폴더에 [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip)과 [duet-build.sigstore.json](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/duet-build.sigstore.json)을 원래 이름으로 저장하세요.
아래 커밋 전체를 별도 승인 기록과 대조하세요. 신뢰 루트를 받으려면 인터넷 연결이 필요합니다.
그 폴더에서 실행하세요. GitHub CLI 2.102.0으로 시험했습니다.

```sh
gh attestation verify Duet-offline.zip \
  --bundle duet-build.sigstore.json \
  --repo fjvbn2003/duet-lab \
  --signer-workflow fjvbn2003/duet-lab/.github/workflows/ci.yml \
  --source-ref refs/heads/main \
  --source-digest a9ebd019edb9437c608f5c020348ce8ecbb5b483 \
  --deny-self-hosted-runners &&
echo "Verified Duet-offline.zip"
```

명령이 성공하고 `Verified Duet-offline.zip`이 표시되어야 계속할 수 있습니다.
[로컬 증명 파일](https://cli.github.com/manual/gh_attestation_verify)은 서명 당시의 저장소 이름을 확인합니다.
이후 저장소 이름이 바뀌거나 다른 소유자가 그 이름을 다시 썼는지 알 수 없습니다.
현재 저장소까지 확인하려면 아래 로그인 방식을, 폐쇄망에서는
[오프라인 검증 절차](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)를 따르세요.
검증한 ZIP을 빈 폴더에 풀고 [주문 두 건을 복원](deployment.ko.md)하세요.

### GitHub에서 네 파일 모두 대조하기

이미 GitHub CLI에 로그인한 인터넷 연결 환경에서 진행합니다.
`gh`가 로그인을 요청하면 로컬 실습에는 위의 ZIP 검증 방식을 사용해도 됩니다.

새 디렉터리에서 시작하세요. 아래는 RC2 예시입니다. 다른 버전을 평가할 때는 태그와 승인한 40자리 Lab 커밋을 함께 바꾸세요. `REVIEWED_COMMIT`은 조직의 검토 기록이나 신뢰하는 Git 사본에서 독립적으로 확인합니다. 같은 위치에서 받은 체크섬만으로는 배포자를 확인할 수 없습니다.

```sh
(
  set -eu
  repo=fjvbn2003/duet-lab
  tag=v0.1.0-rc.2
  rev="${REVIEWED_COMMIT:?approved Lab commit required}"
  gh release download "$tag" --repo "$repo" \
    -p Duet-offline.zip -p duet-tools.tar -p SHA256SUMS \
    -p duet-tools.cdx.json -p Duet-offline.cdx.json
  set -- duet-tools.tar Duet-offline.zip duet-tools.cdx.json Duet-offline.cdx.json
  for asset in "$@"
  do
    gh attestation verify "$asset" --repo "$repo" \
      --signer-workflow "$repo/.github/workflows/ci.yml" \
      --source-ref refs/heads/main --source-digest "$rev" \
      --deny-self-hosted-runners
  done
  shasum -a 256 "$@" | cmp - SHA256SUMS
)
```

`gh`는 네트워크가 연결된 검증 환경에서 사용합니다. [GitHub CLI 검증 옵션](https://cli.github.com/manual/gh_attestation_verify)을 지원하는 버전이 필요합니다. Linux에서 `shasum`이 없으면 각 명령의 `shasum -a 256` 부분을 `sha256sum`으로 바꾸세요. 파일을 반입할 때는 검증한 네 해시를 따로 전달하고 목적지에서 다시 대조합니다. 출처 증명은 빌드와 파일의 연결을 확인합니다. 운영 승인이나 복구 보장을 대신할 수 없습니다.

```sh
(
  set -eu
  test ! -e Duet && test ! -L Duet || exit 1
  unzip -q Duet-offline.zip
  cmp duet-tools.tar Duet/duet-tools.tar
  (cd Duet && shasum -a 256 -c SHA256SUMS)
  python3 -B Duet/duet-lab/duet-lab doctor --evidence Duet --lang ko
  python3 -B Duet/duet-lab/duet-lab demo --lang ko
)
```

`Duet/SOURCES.txt`에서 13개 저장소의 커밋을 확인합니다. ZIP만 받았다면 해당 파일의 출처와 승인한 해시를 확인하고 `cmp`는 건너뛰세요. 실행 파일로 사용하려면 [버전 전환과 롤백](deployment.ko.md)을 따르세요.

## 소프트웨어 구성 목록의 범위

두 `.cdx.json` 파일은 [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) 형식의 소프트웨어 자재 명세서(SBOM)입니다. `metadata.component.hashes`를 검증한 배포 파일과 먼저 대조하세요. 최상위 버전은 Lab 빌드 커밋이고 각 프로젝트의 버전은 해당 소스 커밋입니다. 각 파일에는 소속 묶음(`duet:archive`), 그 안의 경로(`duet:path`), 바이트 수와 SHA-256이 있습니다. 같은 경로라도 ZIP에 포함된 소스와 내부 tar의 파일을 구분합니다.

구성 범위는 `incomplete_first_party_only`입니다. 프로젝트가 선언한 라이선스를 표시합니다. 별도로 설치하는 Python, Git, 서비스 이미지, 개발 의존성과 현장 설정은 제외합니다. 실제 배포 환경은 별도로 조사하세요. 빌드 출처 증명은 파일의 생성 이력을 확인하며 취약점이나 라이선스 검토를 대신하지 않습니다.

## 독립적으로 다시 만들기

승인한 Lab 커밋의 깨끗한 Git 사본에서 실행하세요. Git과 Python 3.9 이상이 필요합니다. ZIP 안의 소스에는 Git 개체가 없어 아래 빌드에는 사용할 수 없습니다. `DOWNLOADS`에는 다섯 파일을 받은 디렉터리의 절대 경로를 지정합니다.

```sh
(
  set -eu
  test "$(git rev-parse HEAD)" = "${REVIEWED_COMMIT:?approved Lab commit required}"
  python3 -B duet-lab bundle build --fetch --out rebuilt.tar
  python3 -B -m duet_lab.kit --fetch --archive rebuilt.tar --release-dir rebuilt
  for file in duet-tools.tar Duet-offline.zip duet-tools.cdx.json Duet-offline.cdx.json SHA256SUMS
  do
    cmp "rebuilt/$file" "${DOWNLOADS:?absolute download directory required}/$file"
  done
)
```

`--release-dir`은 새 디렉터리만 허용합니다. ZIP만 만들 때는 `--out rebuilt.zip`으로 바꿉니다. 오프라인 재현은 두 `--fetch`를 각각 `--checkouts "$SOURCES"`로 바꿉니다. `SOURCES` 아래에 도구 이름별 Git 저장소 12개가 있어야 합니다. tar는 작업 디렉터리의 파일을 승인한 해시와 대조하고, ZIP은 명시된 커밋의 Git 개체만 읽습니다. ZIP은 항목 순서·시각·권한을 고정하고 압축 라이브러리에 따른 차이를 피하기 위해 원본 바이트를 저장합니다.

## 릴리스 담당자

[CI](../.github/workflows/ci.yml)에서 공개 PR은 GitHub 제공 러너에서만 시험합니다. `main`의 검사와 브라우저·여섯 엔진 시험이 통과한 뒤에만 묶음을 만듭니다. 검토한 커밋에서 `attest`를 선택해 수동 실행합니다. 별도 작업에서 같은 실행에서 만든 ZIP과 tar, 두 구성 목록에 [빌드 출처 증명](https://docs.github.com/en/actions/concepts/security/artifact-attestations)을 생성합니다. 이 작업은 프로젝트 코드를 실행하거나 릴리스를 게시하지 않습니다.

재현 빌드, 실습, 설치, 롤백과 다른 OS에서의 검증이 끝난 파일만 초안에 올리세요. 전체 커밋, SHA-256, 호환성, 한계와 롤백 절차를 기록합니다. 초안에서 다시 내려받아 검증하고 사전 릴리스로 게시합니다. 공개 다운로드도 다시 대조하세요. 변경이 생기면 기존 태그를 이동하지 않고 새 버전을 발급합니다.
