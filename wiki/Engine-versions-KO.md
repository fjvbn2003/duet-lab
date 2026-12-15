[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [English](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)

## 시험한 버전과 업그레이드 점검

**같은 태그라도 실제 파일은 달라질 수 있습니다.** 이 표는 [검토한 Lab 커밋](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/examples/fieldwork.json)의 클라이언트와 함께 확인한 한 환경의 기록입니다. 지원 범위 전체를 뜻하지 않습니다. 앞의 열 가지는 Linux amd64에서 확인한 이미지이고, Git과 SQLite는 복원에 쓴 호스트 런타임입니다.

| 프로젝트와 코드 | 확인한 버전 | 시험 입력 또는 실행 조건 |
| --- | --- | --- |
| [pgduet · d746336](https://github.com/fjvbn2003/pgduet/commit/d74633660f4ecbe3fd4bf659d893af1697ab3def) | PostgreSQL 16.16 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [mariaduet · e06f671](https://github.com/fjvbn2003/mariaduet/commit/e06f6717d951a83ab1c9c7901caeb0634c3bc645) | MariaDB 11.8.10 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [valkeyduet · 4960316](https://github.com/fjvbn2003/valkeyduet/commit/49603164562df1a22ace9bb188bbe26217671e5a) | Valkey 9.2.2 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [clickduet · 883c8fd](https://github.com/fjvbn2003/clickduet/commit/883c8fd6effcb27b92a0e37eba8d5dd04b64ac56) | ClickHouse 26.8.61.11 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [etcdduet · 1641d80](https://github.com/fjvbn2003/etcdduet/commit/1641d807751e4ea7a44733e86206c7ea67d004aa) | etcd 3.7.4 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [weedduet · 3ef5ce0](https://github.com/fjvbn2003/weedduet/commit/3ef5ce00812f95dcff68b0c29eeac3e5ca22d081) | SeaweedFS 3.85 | [engines.lock.json](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/engines.lock.json) |
| [couchduet · b29ad71](https://github.com/fjvbn2003/couchduet/commit/b29ad714494be51aedc7859048c5bfdd25146e21) | CouchDB 3.5.3 | [tests/runtime.py](https://github.com/fjvbn2003/couchduet/blob/b29ad714494be51aedc7859048c5bfdd25146e21/tests/runtime.py) |
| [natsduet · 029f085](https://github.com/fjvbn2003/natsduet/commit/029f085d8861ae487ac38e8cfd9a1a8e4629b727) | NATS 2.15.3 | [tests/runtime.py](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/tests/runtime.py) |
| [s3duet · 5851c89](https://github.com/fjvbn2003/s3duet/commit/5851c89cd0bff021e84e17ba37617e061c39171f) | RustFS 1.0.7 | [tests/runtime.py](https://github.com/fjvbn2003/s3duet/blob/5851c89cd0bff021e84e17ba37617e061c39171f/tests/runtime.py) |
| [ociduet · 1f0c500](https://github.com/fjvbn2003/ociduet/commit/1f0c500d52639c5ce20e47410c551f3e14700f77) | Distribution 3.1.4 | [tests/runtime.py](https://github.com/fjvbn2003/ociduet/blob/1f0c500d52639c5ce20e47410c551f3e14700f77/tests/runtime.py) |
| [gitduet · 5247cff](https://github.com/fjvbn2003/gitduet/commit/5247cff7246a26669cee6971cb833bf88b209e91) | Git 2.52.1 | [README](https://github.com/fjvbn2003/gitduet/blob/5247cff7246a26669cee6971cb833bf88b209e91/README.md) |
| [sqliteduet · bd1063e](https://github.com/fjvbn2003/sqliteduet/commit/bd1063e3334ea434763bd210501bb4c87934dc4a) | SQLite 3.34.1 | [README](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/README.md) |

### 내가 받은 파일부터 확인하기

[배포 파일의 출처와 해시](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/release.ko.md)를 확인하세요. 클라이언트를 롤백해도 DB의 저장 형식과 서버 버전은 바뀌지 않습니다. 서비스 이미지와 실제 데이터는 오프라인 ZIP에 들어 있지 않습니다. 도구별로 가져온 이미지의 원본 다이제스트와 대상 플랫폼을 따로 기록하세요.

SQLite 예제는 Python에 연결된 SQLite를 사용합니다. 다음 첫 줄로 그 버전을 확인하세요. Git을 시험할 때만 두 번째 줄이 필요합니다.

```sh
python3 -c "import sqlite3, sys; print(sys.version.split()[0], sqlite3.sqlite_version)"
git --version
```

### 엔진 버전이 달라졌을 때

1. 기존 버전과 새 버전에 같은 합성 데이터를 준비합니다. 두 서비스 노드와 분리된 시험용 데이터만 사용합니다. A에서 성공한 요청 ID와 값을 별도 기록하고 B에서 실제로 읽어 봅니다.
2. 한 번에 한 조건만 바꿉니다. 복제 연결을 끊고, 요청이 거절됐는지 성공했는지 결과가 불확실한지 구별합니다. B를 승격하거나 쓰기 경로를 자동 변경하지 않습니다.
3. 양쪽의 역할과 데이터, 누락·중복을 [요청 기록과 대조](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/reconciliation.ko.md)합니다. 백업을 새 위치에 복원해 다시 확인합니다. 두 노드가 동시에 정상으로 보여도 이 단계를 생략하지 마세요.
4. 이전 버전으로의 복귀는 데이터 형식과 복원 절차를 먼저 확인합니다. 업그레이드한 데이터 디렉터리에 구버전 서버를 바로 연결하지 마세요. PostgreSQL 혼용 시 [스키마 복사 방향](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/docs/versions.md)을 확인하세요. 새 버전에서 이전 버전으로 자동 복사가 거절되면 각자 스키마를 준비한 시험에서만 다시 확인하세요.

### 호환성 문제를 제보할 때

[기여 안내](https://github.com/fjvbn2003/duet-lab/blob/main/CONTRIBUTING.md)에 따라 도구 커밋, 두 엔진 버전과 플랫폼, 재현할 최소 입력, 예상 결과와 실제 결과, 복구 후 남은 차이를 남겨주세요. 재현에 실제 고객 정보나 인증 자료를 사용하지 마세요. [보안 문제는 비공개로 신고](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md)하세요.

---

[도구 12개 비교하기](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool-KO) · [설치·업데이트·롤백](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO)
