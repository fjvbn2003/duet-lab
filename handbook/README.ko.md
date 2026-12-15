# Duet Wiki에 기여하기

[English](README.md) · [안내서 열기](https://fjvbn2003.github.io/duet-lab/guide.html?lang=ko) · [GitHub Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

오프라인에서 읽으려면 제목 위의 **오프라인 저장** 또는 하단의 **안내서 저장**을 선택하세요. 저장한 HTML 파일을 열면 서버 없이도 두 백업을 바꿔 보고 언어 전환, 검색, 인쇄를 할 수 있습니다. ↗ 표시가 있는 링크는 인터넷 연결이 필요합니다. 이 파일에는 설명과 예시가 들어 있습니다. 도구를 실행하려면 [사전 릴리스](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.1)를 따로 받아 검증하세요.

## PR로 수정 제안하기

1. [포크](../BRANCHING.md)의 최신 `main`에서 작업용 브랜치를 만드세요. Wiki 저장소에 쓸 권한은 필요 없습니다.
2. [Markdown 원본](../wiki/)에서 영어 페이지와 `-KO` 한국어 페이지를 같이 고칩니다. 새 페이지는 두 언어 모두 `Home.md`와 `_Sidebar.md`에 연결하고 이전·다음 링크를 확인하세요. 첫 줄의 이동 링크와 빈 줄 다음에 `##` 제목을 두고 `###` 소제목, 구분선 아래의 이동 링크 순으로 구성합니다.
3. 코드 블록에는 `sh` 또는 `text`를 지정합니다. 두 언어의 셸 명령은 언어 옵션을 제외하고 동일해야 합니다. 링크에는 전체 HTTPS 주소를 사용합니다. 인증 정보, 실제 호스트 이름과 운영 기록은 넣지 마세요.
4. `docs/guide.html`을 다시 만들어 원본과 함께 PR에 넣습니다. 브라우저 예시와 바꾼 명령을 격리된 환경의 합성 데이터로 시험하고 **실패했을 때** 보이는 결과까지 적어 주세요.

기본 검사는 Python 3.9 이상에서 패키지 설치 없이 동작합니다. 안내서를 다시 만들 때는 Python 3.12와 인터넷 연결이 필요합니다. 저장소 루트에서 POSIX 셸로 아래 명령을 실행하세요.

```sh
envdir="$(mktemp -d)"
python3.12 -m venv "$envdir/guide"
py="$envdir/guide/bin/python"
"$py" -I -m pip install --require-hashes --only-binary=:all: --no-deps -r handbook/requirements.txt
"$py" -B -m handbook.build --write
"$py" -B -m handbook.build
python3 -B -m handbook.sources
python3 -B -m unittest discover -s tests -p test_wiki.py
git diff --check
```

변경 내용을 검토하세요. 임시 폴더의 가상 환경은 작업 후 지워도 됩니다. 원본 검사는 목차, 셸 예시, 페이지 연결, Wiki 해시와 내장 파일을 확인합니다. CI에서는 파일을 처음부터 다시 만들고 [Chrome 오프라인 검사](../tests/browser/pages.test.cjs)도 진행합니다. 설명이 정확한지, 실제 복원이 되는지는 직접 확인해야 합니다.

## 좋은 문서의 기준

| 독자의 질문 | 문서에 담을 내용 |
| --- | --- |
| 우리 환경에서 쓸 수 있나요? | 시험한 버전과 사례, 피해야 할 조건과 검토할 대안 |
| 안전하게 따라 할 수 있나요? | 준비물, 시작 폴더, 권한, 네트워크, 예시 입력, 예상 출력, 변경 사항과 정리 방법 |
| 여기서 멈춰도 되나요? | 실패나 결과 불명 사례, 계속 막아 둘 동작, 보존할 증거와 재시도 방법 |
| 운영할 수 있나요? | 허용 손실과 중단 시간 검증, 독립적인 대조, 앱 확인과 롤백 훈련 |

문서의 효과를 보려면 처음 온 동료가 도움 없이 [도입 실습](../wiki/Pilot-KO.md)을 진행하도록 해 보세요. 준비 시간, 첫 복원 성공 시점, 도움이 필요했던 곳, 오래된 백업의 해석과 격리 여부가 불확실할 때의 판단을 기록합니다. 현장 기록은 내부에 보관하세요. [짧은 실습 후기](https://github.com/fjvbn2003/duet-lab/issues/new?template=tryout.yml)에는 공개 예시만 사용합니다. 자동 시험과 사람이 직접 성공한 결과는 따로 집계합니다.

### 참고한 프로젝트

[Litestream](https://litestream.io/getting-started/)은 준비물을 알려주고 다른 파일에 복원합니다. [restic](https://restic.readthedocs.io/en/stable/045_working_with_repos.html)은 기본 검사 범위와 데이터 전수 검사에 드는 시간·전송 비용을 구분합니다. [PostgreSQL](https://www.postgresql.org/docs/18/warm-standby-failover.html)은 전환 후 기존 쓰기 노드가 돌아올 상황을, [etcd](https://etcd.io/docs/v3.6/op-guide/recovery/)는 복원 후 캐시나 변경 구독을 쓰는 클라이언트를 다룹니다. 문서 작성과 검증에 참고하되 실제 복구는 해당 엔진과 구성에 맞는 절차를 따라야 합니다.

## 검토 후 공개하기

관리자는 검토한 페이지를 별도 [GitHub Wiki 저장소](https://docs.github.com/en/communities/documenting-your-project-with-wikis/about-wikis)에 반영합니다. Pages는 `docs/`의 안내서를 제공합니다. Wiki를 새로 복제하고 마지막으로 공개한 원본과 대조하세요. 직접 고친 내용이 있으면 PR을 통해 원본에 먼저 반영합니다. 이름 변경과 삭제를 포함해 변경된 Markdown을 확인한 뒤 아래 명령으로 수정한 Wiki 사본을 비교하세요. Lab 저장소 옆에 Wiki 사본이 있을 때 Lab 루트에서 실행합니다.

```sh
python3 -B -m handbook.sources --compare ../duet-lab.wiki
```

대조에 성공한 뒤 일반적인 빨리 감기 방식으로만 푸시합니다. 로그인하지 않은 상태로 공개 페이지와 언어 전환, 링크와 오프라인 다운로드를 다시 확인하세요. 외부 PR에는 게시 권한을 주지 마세요.
