[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Contributing)

## 첫 기여와 브랜치 전략

### 도구별로 시험 한 가지 고르기

아래 링크는 각 저장소의 기여 안내로 연결됩니다. 재현 명령은 **그 도구를 받은 폴더**에서 실행하세요. Duet Lab에서 실행하는 명령은 다음 절에 있습니다.

| 저장소 | 직접 확인할 내용 |
| --- | --- |
| [pgduet](https://github.com/fjvbn2003/pgduet/blob/main/CONTRIBUTING.ko.md) | 복제가 끊겼는데 `/writer`만 200입니다. 그럴 수 있나요? |
| [mariaduet](https://github.com/fjvbn2003/mariaduet/blob/main/CONTRIBUTING.ko.md) | B가 응답하지 않고 A는 쓰기를 허용합니다. 두 오류가 모두 남나요? |
| [valkeyduet](https://github.com/fjvbn2003/valkeyduet/blob/main/CONTRIBUTING.ko.md) | 접속 거절 직전에 `AUTH failed`가 찍혔습니다. 어느 오류가 먼저인가요? |
| [clickduet](https://github.com/fjvbn2003/clickduet/blob/main/CONTRIBUTING.ko.md) | 서버를 멈추다 137이 나왔습니다. Keeper까지 멈췄을까요? |
| [etcdduet](https://github.com/fjvbn2003/etcdduet/blob/main/CONTRIBUTING.ko.md) | 같은 내용으로 복구를 다시 미리 봤습니다. 첫 승인 번호가 통할까요? |
| [weedduet](https://github.com/fjvbn2003/weedduet/blob/main/CONTRIBUTING.ko.md) | 두 서버에 똑같은 파일이 빠졌습니다. 기준 목록은 어디서 구하나요? |
| [sqliteduet](https://github.com/fjvbn2003/sqliteduet/blob/main/CONTRIBUTING.ko.md) | 복사 중에 커밋한 행이 백업에도 있어야 할까요? |
| [couchduet](https://github.com/fjvbn2003/couchduet/blob/main/CONTRIBUTING.ko.md) | `invoice` 한 건의 충돌 때문에 다른 문서까지 멈췄나요? |
| [natsduet](https://github.com/fjvbn2003/natsduet/blob/main/CONTRIBUTING.ko.md) | 메시지 수는 같은데 네 번째 본문이 다릅니다. 어디서부터 다시 보낼까요? |
| [s3duet](https://github.com/fjvbn2003/s3duet/blob/main/CONTRIBUTING.ko.md) | 이름과 크기가 같은데 본문이 다릅니다. 새 키부터 옮겨도 될까요? |
| [ociduet](https://github.com/fjvbn2003/ociduet/blob/main/CONTRIBUTING.ko.md) | 태그가 옮겨간 뒤 이미 보낸 레이어는 어떻게 세나요? |
| [gitduet](https://github.com/fjvbn2003/gitduet/blob/main/CONTRIBUTING.ko.md) | 태그 하나가 바뀌었습니다. `main`은 그대로인가요? |

### 위키 번역으로 시작하기

첫 복원 안내의 [한국어](https://github.com/fjvbn2003/duet-lab/blob/main/wiki/First-restore-KO.md)와 [영어](https://github.com/fjvbn2003/duet-lab/blob/main/wiki/First-restore.md)를 열어 보세요. 처음 읽는 사람이 두 번역에서 같은 결과를 얻는지 확인합니다. 한글 설명에서 오타를 발견하면 포크에서 원본을 고치고 수정 제안을 `main`으로 보내세요. Wiki 편집 권한은 필요 없습니다.

1. **실행 위치**는 `Duet` 폴더입니다. 운영 데이터나 계정이 필요한 단계가 생기면 멈추세요.
2. **명령**은 [첫 실습](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)의 셸 블록만 복사하세요. 예상 출력 다섯 줄과 명령 프롬프트는 섞지 마세요.
3. **예상 결과와 중단 조건**을 함께 확인하세요. 첫 복원에 주문 43이 없고 오래된 사본을 거부해야 합니다. 새 사본에도 43이 없으면 실습을 완료한 것으로 표시하지 마세요.
4. [안내서 다시 만들기](https://github.com/fjvbn2003/duet-lab/blob/main/handbook/README.ko.md)를 따라 출력 파일까지 검토하고, PR에는 막힌 단계와 고친 뒤의 결과를 합성 데이터로 적습니다.

### 로컬에서 재현할 수 있는 작은 사례로 시작하세요

키보드만으로 [실습 화면](https://fjvbn2003.github.io/duet-lab/manual.html?lang=ko)을 끝까지 진행하거나, 시간 초과 후 뒤늦게 성공한 요청을 합성 데이터로 만드세요. [관련 이슈](https://github.com/fjvbn2003/duet-lab/issues)를 먼저 확인합니다. 코드 문제는 해당 도구 저장소에서, 여러 도구의 비교와 실습은 Duet Lab에서 다룹니다.

포크를 복제하고 [브랜치 안내](https://github.com/fjvbn2003/duet-lab/blob/main/BRANCHING.md)에 따라 `upstream`을 등록하세요. 아래 명령은 **Lab** 루트에서 실행합니다.

```sh
git fetch upstream main
git switch -c test/late-receipt upstream/main
python3 -B -m unittest discover -s tests
python3 -B examples/acknowledgements.py
```

1. 작업별로 짧은 브랜치를 사용합니다. 먼저 실패를 재현하고 고친 뒤 같은 검사를 반복합니다. 기존 측정값은 손으로 바꾸지 마세요.
2. 한 가지 변경만 담아 포크에서 `main`으로 PR을 엽니다. 초안도 좋습니다. 재현 명령, 이전과 이후 결과, 기존 데이터에 미칠 영향, 되돌리는 방법을 적습니다.
3. 역할 변경이나 복구 로직에는 거부되는 경우와 재시도 사례를 포함합니다. 인증·저장 형식과 역할 변경은 다른 사람의 검토를 받으세요.
4. Wiki를 수정하려면 [공통 문서](https://github.com/fjvbn2003/duet-lab/tree/main/wiki)나 [도구별 사례](https://github.com/fjvbn2003/duet-lab/tree/main/handbook/projects)에서 두 언어판을 함께 고치세요. [안내서 생성 방법](https://github.com/fjvbn2003/duet-lab/blob/main/handbook/README.ko.md)에 따라 `docs/guide.html`을 다시 만들어 같은 PR에 넣으세요. 작은 오타는 페이지와 수정 문구만 이슈에 남겨도 좋습니다.

처음 이용한 과정은 [도입 시험](https://github.com/fjvbn2003/duet-lab/wiki/Pilot-KO)의 마지막 단계를 참고해 **Try a restore** 양식(`tryout.yml`)으로 알려주세요. 사내 평가표는 공유하지 마세요.

[전체 기여 가이드](https://github.com/fjvbn2003/duet-lab/blob/main/CONTRIBUTING.ko.md) · [공개 CI](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml) · [보안 문제는 비공개로 신고](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md)

키, 접속 주소, 고객 기록, 내부 로그를 올리지 마세요. 컨테이너 실험에는 운영 환경과 분리된 호스트를 사용하세요.

---

[실패한 단계부터 확인하기](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting-KO)
