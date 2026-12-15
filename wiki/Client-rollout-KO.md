[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout)

## 설치·업데이트·롤백

`deploy`는 계정별 클라이언트를 선택합니다. 서버 업그레이드와 데이터 복원은 별도로 계획하세요. **두 노드의 역할과 복제가 예상과 다르면 멈춥니다.**

### 반입과 준비

1. [검증 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.ko.md)를 따라 ZIP, 도구 tar, 구성 목록 두 개의 빌드 출처와 해시를 확인합니다. 승인 기록은 반입 파일과 분리합니다.
2. ZIP에는 서버 이미지와 운영 키가 없습니다. 서비스 버전과 CPU 아키텍처를 고른 뒤 승인한 이미지와 인증서를 별도로 준비하세요. Linux 또는 macOS에서 도구별 [필수 항목](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)을 확인합니다.
3. `Duet/duet-lab`에서 작업합니다. `APPROVED_SHA256` 환경 변수에 검토한 **duet-tools.tar**의 SHA-256을 설정합니다. 아래 예는 새 설치입니다. 본인만 쓰는 로컬 경로를 선택하세요.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
)
```

`stage`는 파일을 준비하고 `switch`는 계획만 보여줍니다. `none`은 선택한 버전이 없다는 뜻입니다. 기존 설치에서는 `status`의 선택을 별도 기록과 대조하세요.

### 계획 검토 후에만 적용하기

아래 명령은 새 설치에서 현재 선택이 `none`일 때만 사용합니다. **B에서 먼저** 대상 해시와 도구 목록을 검토하고 승인한 뒤 실행하세요. 이번 단계는 계정의 클라이언트만 활성화합니다. 서비스 쓰기 권한은 바뀌지 않습니다. 마지막 줄은 포함된 PostgreSQL 도구의 버전만 표시합니다.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  "$tools/bin/pgduet" --version
)
```

### 한 대씩 검증하기

- [업데이트·롤백 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.ko.md)를 참고하세요. `deploy path`로 얻은 승인 경로에서 사용할 도구의 버전과 읽기 전용 검사를 실행합니다. 복제와 쓰기 제한을 확인한 뒤 A로 넘어갑니다.
- 중단되면 `status`와 `path`를 다시 조회하세요. 오류가 발생했어도 선택이 바뀌었을 수 있습니다. 예상과 다르면 증거를 남기고 덮어쓰지 마세요.
- 이전 Lab과 tar, 승인 해시를 함께 보관합니다. 되돌릴 때 현재 해시와 이전 해시를 각각 `--from`과 `--to`로 지정해 계획부터 검토합니다. 클라이언트를 되돌려도 이미 적용한 SQL과 데이터는 남습니다.

---

[시험한 버전과 업그레이드 점검](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO) · [두 서버에서 SQLite 복원하기](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)
