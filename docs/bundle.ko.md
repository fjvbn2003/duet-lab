# 외부 접속이 제한된 환경으로 도구 반입하기

[English](bundle.md) · [도구별 커밋](../clients.lock.json) · [두 노드 시험](../examples/client-trials.json) · [전체 묶음 SHA-256](../examples/duet-tools.sha256) · [복구 훈련](manual.ko.md)

Linux 또는 macOS와 Python 3.9 이상을 사용하세요. 반출·반입 환경 모두에서 같은 커밋의 Duet Lab을 검토하고 승인합니다. [도구 파일](../clients.lock.json)과 [서비스 이미지](../engines.lock.json)의 해시도 먼저 확인하세요. 묶음에는 명령행 도구 12개, PostgreSQL용 SQL과 상태 확인 프로그램, 라이선스, 원본 커밋별 파일 목록과 `SHA256SUMS`가 들어 있습니다. Duet Lab 자체와 서비스 이미지, 인증 정보, 시스템 의존성은 따로 준비합니다. 도구를 준비할 때 관리자 권한은 필요하지 않습니다.

### 어떤 버전으로 시험했나요?

- **현재 묶음**의 `clients.lock.json`에는 실행 파일, `sql/pgduet.sql`, `lib/serve.py`, 시험 원본의 SHA-256이 있습니다. ZIP을 만들 때 12개 소스에서 [측정값](../examples/client-trials.json)을 다시 계산합니다. 설치 전에 [도구별 기록을 오프라인에서 확인](deployment.ko.md#도구별-시험-기록-확인)하세요.
- **새 실험**에서 `run`, `restore`와 새 응답 비교는 현재 도구와 `engines.lock.json`의 서비스 이미지 해시를 사용합니다. tar만 전달받았다면 `bundle verify`로 확인하세요. tar에는 소스 트리와 시험 원본이 들어 있지 않습니다.
- **과거 실험**의 [사례별 기록](../examples/fieldwork.json), [RC1 해시](../examples/fieldwork.sha256)와 스키마 1의 응답 비교는 당시 입력을 유지합니다. 예전 묶음은 해당 버전의 Lab과 함께 보관하세요. 실행 파일만 바꾸면 검증에 실패합니다.

[공개된 RC2 ZIP](release.ko.md)은 [도구 목록](../examples/rc2/clients.lock.json),
[측정 기록](../examples/rc2/client-trials.json)과 [tar 해시](../examples/rc2/duet-tools.sha256)가
따로 있습니다. RC2에는 `pgduet serve`가 없습니다. 이 기능이 필요하면 `lib/serve.py`가
포함된 커밋을 검토한 뒤 아래 절차로 묶음을 만드세요. pgduet를 옮길 때는 `bin`, `lib`,
`sql`을 함께 두세요. `--help`는 셸 스크립트만 있어도 열립니다.

## 1. 묶음을 받거나 직접 만들기

승인한 커밋의 [main CI 성공 기록](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml?query=branch%3Amain)에서 Artifacts 아래의 `duet-tools.tar`를 받으세요. [GitHub 로그인 및 읽기 권한](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)이 필요합니다. 워크플로에서는 30일 보관을 요청합니다. 아래처럼 신뢰하는 Duet Lab 저장소에서 직접 만들 수도 있습니다. 사용하지 않은 파일 이름을 지정하세요. `--fetch`는 GitHub에서 선택한 도구의 고정 파일만 내려받습니다.

```sh
./duet-lab bundle build --fetch --out duet-tools.tar --json
```

내부 빌드 환경에서는 `--fetch` 대신 `--checkouts /reviewed`를 사용할 수 있습니다. `/reviewed/pgduet/bin/pgduet`, `/reviewed/pgduet/lib/serve.py`, `/reviewed/pgduet/sql/pgduet.sql`과 다른 저장소의 `bin/` 파일을 준비합니다. 빌더는 현재 검토한 커밋의 해시와 실제 파일 바이트를 대조합니다. 로컬 브랜치 이름이나 무관한 파일은 사용하지 않고 다른 저장소의 테스트를 포함하거나 실행하지도 않습니다.

### 전체 ZIP 만들기

소스와 오프라인 안내서, 도구별 시험 기록까지 필요할 때는 ZIP을 쓰세요.
승인한 커밋의 [CI 실행 기록](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml?query=branch%3Amain)에서
`Duet-offline.zip`, tar, CycloneDX 목록 두 개와 `SHA256SUMS`를 받습니다.
다섯 파일의 실행 번호가 같아야 합니다.

직접 만들려면 변경 사항이 없는 **같은 Lab 커밋**의 Git 저장소에서 시작하세요.
Git과 Python 3.9 이상, GitHub 연결이 필요합니다. 아래 명령은 커밋과 새 임시 폴더를
출력합니다. 파일을 확인한 뒤 그 안의 `kit` 폴더를 따로 보관하세요.
이 명령으로 만든 파일은 로컬에만 남습니다.

**HAProxy 예제에서 묶음 검사가 중단된다면** 오류에 나온 파일을 먼저 살펴보세요.
`pgduet`과 `weedduet`의 설정 두 개와 [승인 코드](../examples/approved_route/README.ko.md)는 함께 검토합니다.
오래된 `backup` 예제는 검토 전에 요청을 B로 보낼 수 있습니다. 이전 설정을 끼워 넣거나 검사값만 바꾸지 마세요.

```sh
(
  set -eu
  umask 077
  git rev-parse HEAD
  work=$(mktemp -d "${TMPDIR:-/tmp}/duet.XXXXXXXX")
  printf '%s\n' "$work"
  python3 -B duet-lab bundle build --fetch --out "$work/duet-tools.tar"
  python3 -B -m duet_lab.kit --fetch --archive "$work/duet-tools.tar" \
    --release-dir "$work/kit"
  cd "$work/kit"
  if command -v sha256sum >/dev/null; then
    sha256sum -c SHA256SUMS
  else
    shasum -a 256 -c SHA256SUMS
  fi
)
```

파일 네 개의 해시를 별도로 검토한 빌드와 대조하세요. 같은 폴더의 `SHA256SUMS`로
복사 중 손상을 확인할 수 있지만 ZIP을 교체할 권한이 있다면 이 파일도 바꿀 수 있습니다.
인터넷이 없는 곳에서는 두 줄에 있는 `--fetch`를 **모두** `--checkouts /reviewed`로
바꾸세요. 도구별 고정 커밋과 시험 기록이 들어 있는 Git 저장소 12개가 필요합니다.
양쪽 서버에서 실행할 명령은 [설치와 롤백](deployment.ko.md)에서 확인하세요.

## 2. 검증하고 새 경로에 풀어 다시 확인하기

묶음을 보호된 경로로 전송합니다. 받는 환경에서는 **독립적으로 신뢰하는** 사본에서 예상 해시를 가져옵니다. 묶음과 함께 온 해시만 보고 승인하면 안 됩니다. 예시의 `examples/duet-tools.sha256`은 별도로 검토한 저장소에 있습니다. 해시가 일치하면 그 기록과 같은 바이트라는 뜻입니다. 승인자 확인은 별도로 해야 합니다.

신뢰하는 저장소의 한 셸에서 아래 명령을 실행합니다. 필요하면 묶음의 경로를 바꾸세요. 접근을 제한한 상위 디렉터리 안에 새 대상 경로를 지정합니다.

```sh
set -eu
umask 077
pin=$(awk 'NR == 1 {print $1}' examples/duet-tools.sha256)
tools="$HOME/duet-tools-$pin"
./duet-lab bundle verify duet-tools.tar --expect-sha256 "$pin"
./duet-lab bundle unpack duet-tools.tar --expect-sha256 "$pin" --directory "$tools"
./duet-lab bundle verify "$tools" --expect-sha256 "$pin"
"$tools/bin/pgduet" --version
```

검증기는 파일 집합, 크기, 내용, 권한과 압축하지 않은 표준 tar의 바이트까지 확인합니다. 신뢰하는 목록에 따라 크기를 제한해 읽으며 일반 압축 해제 명령을 호출하지 않습니다. 비공개 임시 디렉터리에서 다시 검증한 뒤 새 경로에 배치합니다. 기존 경로가 있으면 거부합니다. 마지막 파일 시스템 작업 중 오류가 나면 빈 디렉터리나 이미 완성된 디렉터리가 남을 수 있습니다. 실패 시 중지하고 재시도에는 새 경로를 쓰세요. 작업 내내 상위 디렉터리를 다른 사용자가 변경할 수 없게 보호합니다.

디렉터리는 소유자만 접근할 수 있습니다. 명령은 `0700`, 나머지 파일은 `0600`입니다. 파일 추가, 링크, 내용 또는 권한 변경은 검증 실패로 처리합니다. 로그와 데이터, 인증 정보는 밖에 보관합니다. `--version`이 같은 커밋도 있으므로 커밋과 승인한 해시를 기록하세요.

## 3. 도구를 추가로 내려받지 않고 장애 훈련하기

운영에 사용하기 전에 [비교표에서 선택한 도구의 시험 버전 안내](compare.ko.md)를 읽고 필요한 런타임을 준비합니다. 예를 들어 pgduet은 Bash와 PostgreSQL 클라이언트가 필요합니다. 다른 도구에는 Python이 필요하고 gitduet에는 Git 2.39 이상도 필요합니다. 아래 실험은 전용 로컬 Docker 호스트가 필요합니다. [고정한 이미지 참조](../engines.lock.json)를 미리 적재하고 확인하세요. 외부 통신을 금지하는 환경에서는 해당 차단 정책도 유지하세요.

```sh
./duet-lab run valkey --bundle-dir "$tools" --expect-sha256 "$pin" --json cut.json
./duet-lab restore valkey --bundle-dir "$tools" --expect-sha256 "$pin" --json restored.json
```

`valkey` 대신 다른 복제 엔진 또는 `all`을 지정할 수 있습니다. 첫 쌍을 만들기 전에 디렉터리를 재검증하고 검증한 바이트를 메모리에 보관한 뒤 필요한 이미지가 전부 로컬에 있는지 확인합니다. 하나라도 없으면 중지합니다. 이 옵션은 실험 도구의 소스 다운로드와 명시적인 이미지 가져오기를 생략합니다. Docker나 다른 프로세스의 외부 통신까지 차단하지는 않습니다. 별도 시험 장비를 사용하세요. 두 명령은 폐기 가능한 시험용 데이터만 사용하며 실제 쓰기 트래픽을 옮기거나 대기 노드를 승격하지 않습니다.

## 일부 도구만 선택하기와 롤백

생성, 검증, 반입에 같은 도구들을 명시하세요. 일부만 선택하면 전체 묶음과 해시가 다릅니다. 예시는 PostgreSQL과 S3용입니다. 출력한 해시는 독립된 승인 기록에 보관합니다. 두 번째 명령을 실행하기 전에 수신 측에서 그 승인 기록을 보고 `APPROVED_SUBSET_SHA256`을 지정하세요.

```sh
./duet-lab bundle build --fetch --tool pgduet --tool s3duet --out selected.tar --json
./duet-lab bundle verify selected.tar --tool pgduet --tool s3duet \
  --expect-sha256 "$APPROVED_SUBSET_SHA256"
./duet-lab bundle unpack selected.tar --tool pgduet --tool s3duet \
  --expect-sha256 "$APPROVED_SUBSET_SHA256" --directory "$HOME/duet-selected-1"
```

업그레이드할 때는 별도 경로에 풉니다. 폐기 가능한 데이터로 명령을 시험하고 상대 노드와의 호환성을 확인한 뒤 이전 묶음과 신뢰하는 저장소 사본을 보관하세요. 도구를 되돌리려면 새 경로 사용을 중단하고 이전 경로를 당시 해시로 다시 검증합니다. 실행 파일을 바꿔도 데이터베이스 변경이 되돌아가거나 누락 데이터가 복구되거나 쓰기 권한이 바뀌지는 않습니다.

[버전 선택, 전환 전 확인과 롤백](deployment.ko.md)을 위해 `deploy`를 사용할 수도 있습니다.
