[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/First-restore)

## 주문 두 건 복원하기

**실습 시간은 10분 정도로 잡으세요.** 환경 준비와 다운로드 시간은 별도입니다. 도중에 실제 DB 경로나 암호를 요구하면 중단하세요.

**백업 파일이 멀쩡해도 마지막 주문이 빠질 수 있습니다.** [브라우저 실습](https://fjvbn2003.github.io/duet-lab/recovery.html?lang=ko)에서는 같은 데이터를 두 시점에 복원한 기록을 비교합니다. 아래 실습에서는 서버를 만들지 않고 노트북에 임시 SQLite DB를 만들어 주문을 복원합니다.

### 준비하기

Linux 또는 macOS에서 Python 3.9 이상과 Python에 포함된 SQLite 3.31 이상을 사용합니다. 빈 작업 폴더에서 시작하세요. 운영 DB, 관리자 권한, Docker, pip는 필요 없습니다.

**RC1·RC2에서 s3duet을 쓴다면** 객체 본문이 같아도 매장 번호 같은 메타데이터가 빠질 수 있습니다. [복구 전 확인할 기록](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints-KO)을 먼저 읽으세요.

[오프라인 실습 묶음 받기](https://fjvbn2003.github.io/duet-lab/download.html?lang=ko)에서 [평가판 v0.1.0-rc.2](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2)의 [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip)을 선택하세요. 브라우저에서 파일을 전송하지 않고 크기와 해시를 대조할 수 있습니다. [빌드 출처](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.ko.md)를 따로 확인한 뒤 새 폴더에 압축을 푸세요. GitHub가 자동으로 만든 소스 압축 파일에는 도구 12개가 없습니다.

기록된 실습은 `Duet/START.html`에서 볼 수 있습니다. 직접 복원하려면 터미널에서 **압축을 푼 `Duet` 폴더**로 이동하세요. RC1을 쓰고 있다면 [해당 버전 안내](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.ko.md)를 따르세요.

```sh
python3 -B duet-lab/duet-lab doctor --evidence . --lang ko &&
python3 -B duet-lab/duet-lab demo --lang ko
```

`두 노드 시험 기록 일치`와 `로컬 검사 통과`를 확인하세요. 이 검사는 선택한 도구와 과거 시험 자료를 대조합니다. 실패하면 중단하세요. ZIP을 다시 검증한 뒤 새 폴더에서 시작하세요.

### Git으로 시작할 때

인터넷에 연결된 환경에서는 Lab을 복제한 뒤 시험한 SQLite 클라이언트를 받아 해시를 확인하고 실행합니다.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
python3 -B duet-lab demo --fetch --lang ko
```

### 결과를 읽는 법

`demo`를 실행하면 아래 다섯 줄이 나옵니다. **3단계의 거부는 정상입니다.**

> `1. 주문 42를 백업한 다음 주문 43을 추가했습니다.`
>
> `2. 첫 백업은 검사에 통과했지만 복원 결과는 주문 42뿐입니다. 주문 43이 빠졌습니다.`
>
> `3. 두 번째 요청에 첫 백업을 제시하자 거부됐습니다.`
>
> `4. 다시 백업하고 복원해 주문 42와 43을 모두 확인했습니다.`
>
> `임시 DB와 키를 지웠습니다. 서비스에는 접속하지 않았습니다.`

백업 검사는 파일을 읽을 수 있는지 확인합니다. 주문 43이 들어 있는지는 승인된 주문 목록과 복원된 행을 비교해야 알 수 있습니다.

정상 종료 시 임시 DB와 키를 정리합니다. 이 시험은 한 호스트에서 실행합니다. 두 호스트 사이의 전송과 현재 운영 데이터의 최신성은 [따로 검증](https://github.com/fjvbn2003/duet-lab/blob/main/docs/standby.ko.md)하세요.

**결과가 다르면** `python3 -c "import sqlite3, sys; print(sys.version, sqlite3.sqlite_version)"`으로 실제 런타임을 확인하세요. 네트워크를 쓸 수 없다면 [반입 절차](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.ko.md)를 따르세요. 해시 오류가 나면 실행을 멈추고 검토한 원본을 다시 확인하세요.

### 같은 DB를 두 번 백업하면 어느 쪽을 쓸 수 있나요?

주문 44번이 들어온 뒤 A에서 백업을 두 번 만들었습니다. 중간에 바뀐 주문은 없습니다. DB 본문은 한 바이트도 다르지 않습니다. B는 방금 두 번째 백업을 요청했습니다. 그림의 01과 02는 서로 다른 두 요청 번호를 짧게 표시한 것입니다.

[![첫 백업은 저장되지 않습니다. 새 백업은 저장되지만 승인한 해시가 맞아야 복원됩니다.](https://fjvbn2003.github.io/duet-lab/two-requests.ko.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko#Same-data-KO)

**직접 해 보려면** [Duet Lab 소스](https://github.com/fjvbn2003/duet-lab) 폴더에서 `python3 -B duet-lab demo --help`에 `--same-data`가 있는지 확인하세요. RC1과 RC2에는 없습니다. 다음 명령은 지정된 버전의 `sqliteduet`을 내려받아 검사한 뒤 한 컴퓨터의 임시 폴더 A와 B를 씁니다.

```sh
python3 -B duet-lab demo --same-data --fetch --lang ko
```

인터넷이 차단된 곳에서는 이 옵션이 있는 시험용 ZIP을 풀고 `Duet/duet-lab`에서 `--fetch`만 빼고 실행하세요.

```text
A에서 주문 42, 43, 44를 두 번 백업했습니다. 두 DB 파일은 한 바이트도 다르지 않았습니다.
두 번째 요청에 첫 백업을 보내자 B가 저장을 거부했습니다.
새 백업은 저장됐습니다. 잘못된 해시로 복원을 요청하자 B가 거부했습니다.
A에서 확인한 해시로 복원하자 B에서 42, 43, 44가 모두 보였습니다.
이 컴퓨터에서 실습에 쓴 임시 폴더 A와 B를 지웠습니다.
```

**해시는 어떤 DB를 승인했는지, 요청 번호는 어느 전송에 답했는지 알려 줍니다.** 실습에서는 프로그램이 A에서 해시를 계산합니다. 이전 사본을 검토할 때는 원래 요청 번호와 그때 승인한 해시를 쓰세요. 새 요청이 들어왔다면 새 영수증이 필요합니다. 실제 복원에서는 A에서 별도로 확인한 DB 본문의 SHA-256을 쓰고, 마지막에 앱의 성공 기록과 주문 번호를 대조하세요. [두 서버에서 실습하기](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)

---

[그림으로 보는 복구 사례 12개](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills-KO)
