# 오프라인 배포본 검증하기

[English](release.md) · [처음 사용하기](deployment.ko.md) · [도구만 만들기](bundle.ko.md) · [기여 안내](../CONTRIBUTING.ko.md)

## 무엇을 받아야 할까요?

| 릴리스 파일 | 내용 | 첫 단계 |
|---|---|---|
| `Duet-offline.zip` | 한·영 시작 화면, 여섯 실습 화면, 도구 12개, Lab과 도구별 소스·라이선스, 시험 기록 | 검증한 뒤 `Duet/START.html` 열기 |
| `duet-tools.tar` | ZIP에 들어 있는 것과 동일한 도구 12개 및 pgduet SQL | 승인된 같은 버전의 Lab에서 `bundle verify` 실행 |
| `Duet-offline.cdx.json` | ZIP의 파일별 해시, 13개 저장소와 ZIP 안의 tar 구성 | 반입 전 소스와 라이선스 검토 |
| `duet-tools.cdx.json` | 설치용 tar 안의 클라이언트 12개, SQL과 부속 파일 | 배포할 도구 목록 대조 |
| `SHA256SUMS` | 위 네 파일의 해시 | 별도 승인 기록과 비교 |

[GitHub 릴리스](https://github.com/fjvbn2003/duet-lab/releases)에서 직접 내려받을 수 있습니다. `Source code`는 Lab만 담고 있습니다. 서비스 이미지, DB와 인증 정보는 배포하지 않습니다. 사전 릴리스는 평가용입니다. 두 노드 장애 복구에는 운영자 판단과 별도로 검증한 백업이 필요합니다.

## 출처와 파일 확인

새 디렉터리에서 시작하세요. 아래는 첫 사전 릴리스 예시입니다. 다른 버전을 평가할 때는 태그와 승인한 40자리 Lab 커밋을 함께 바꾸세요. `REVIEWED_COMMIT`은 조직의 검토 기록이나 신뢰하는 Git 사본에서 독립적으로 확인합니다. 같은 위치에서 받은 체크섬만으로는 배포자를 확인할 수 없습니다.

```sh
(
  set -eu
  repo=fjvbn2003/duet-lab
  tag=v0.1.0-rc.1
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
  python3 -B Duet/duet-lab/duet-lab doctor --lang ko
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
