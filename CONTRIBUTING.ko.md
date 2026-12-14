# duet-lab 기여 안내

[English](CONTRIBUTING.md) · [브랜치와 릴리스](BRANCHING.md) · [비공개 제보](SECURITY.md)

첫 기여로 실패하는 테스트, 재현 가능한 예제, 번역이나 복구 실습 기록을 환영합니다.
장애 코드 하나에 대한 수집기 테스트나 재생 화면의 키보드 조작 테스트를 추가해 보세요.

## 시작하기

1. [이슈 목록](https://github.com/fjvbn2003/duet-lab/issues)에서 같은 작업을 확인하세요.
   사용한 버전, 명령, 예상 결과와 실제 결과를 합성 데이터로 적어 주세요.
2. 포크의 최신 `main`에서 작은 작업 브랜치를 만드세요.
3. 아래 오프라인 검사를 먼저 실행하고, 회귀 테스트가 실패하는지 본 뒤 수정하고 다시 실행하세요.
4. 격리된 환경에서 변경 동작을 확인하고 원본의 `main`으로 PR을 보내세요.
   데이터에 미치는 영향, 테스트 결과, 이전 버전 호환성과 되돌리는 절차를 적어 주세요.
   초안 PR로 일찍 피드백을 받아도 좋습니다.

## 오프라인 검사

```sh
python3 -m unittest discover -s tests -v
./duet-lab replay --report sample.html
python3 examples/acknowledgements.py
```

## 최소 통합 검사

테스트 전용 호스트와 계정을 사용하세요. 테스트에서 예약된 이름의 컨테이너,
네트워크, 볼륨이나 임시 파일을 만들고 지울 수 있습니다. 운영 데이터와 인증 정보를 분리하세요.

```sh
./duet-lab run valkey --json trial.json --report trial.html
```

## 안전 기준

서비스 노드는 두 개로 유지합니다. 별도 관찰자는 테스트 결과만 수집합니다.
상태 이상을 감지해도 자동으로 쓰기 노드를 승격하거나 교체하거나 지우지 않습니다.
복구 변경에는 거부되는 경우, 성공하는 경우, 중단 후 재시도를 포함하세요.
판단할 수 없을 때에는 양쪽 원본을 보존하세요. 공개 자료에서 식별자, 인증 정보,
내부 주소와 로컬 경로를 제거하세요. 취약점은 비공개로 제보해 주세요.

### 대화형 실험 화면 바꾸기

`duet_lab/`의 템플릿을 수정한 뒤 아래 명령으로 GitHub Pages에 올릴 파일을
다시 만들고 같은 커밋에 넣어 주세요. 시험은 실험 기록과 소스 버전, 생성한
페이지가 서로 일치하는지 확인합니다.

```sh
python3 -m duet_lab.catalog --build
./duet-lab replay --report docs/index.html --replace
./duet-lab replay examples/restores.json --report docs/recovery.html --replace
python3 -m unittest discover -s tests
```

영어와 한국어 화면 모두 좁은 화면과 키보드로 사용해 보세요. 새 측정값을
추가할 때는 커밋 ID와 예상한 실패, 합성 데이터로 [재현하는 방법](docs/validation.md#field-guide)을 남겨 주세요.

### 복원 검사

[격리 복원 실습](docs/restore.ko.md)에서 이후 요청이 빠진 이전 백업과 모든 요청을
담은 최신 백업을 각각 확인하세요. 두 노드 정리가 끝난 뒤에만 복원 환경을 기동하세요.
엔진 고정 버전이나 실험 내용을 바꿀 때는 macOS와 Linux에서 각각
`./duet-lab restore all --json 새파일.json`을 실행합니다. 결과를 검토한 뒤
`examples/restores.json`과 `examples/restores.linux.json`을 갱신하세요.
실측값을 손으로 바꾸지 마세요.
