[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Contributing)

## 첫 기여와 브랜치 전략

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
