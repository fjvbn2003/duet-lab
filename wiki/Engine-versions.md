[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions-KO)

## Check versions before an upgrade

**A tag can point to different bytes over time.** These are observations with the clients from the [reviewed Lab revision](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/examples/fieldwork.json). They describe one tested setup. The first ten entries are linux/amd64 images. Git and SQLite are host runtimes used for restores.

| Project and source | Observed version | Input or runtime requirements |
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

### Start with the files you received

[Verify the build and checksums](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/release.md). Rolling back a client leaves the database format and server version unchanged. Service images and live data are outside the offline ZIP. Record the original digest and target platform separately for every image.

The SQLite example uses the library linked to Python. The first line prints its version. Use the second line only when testing Git.

```sh
python3 -c "import sqlite3, sys; print(sys.version.split()[0], sqlite3.sqlite_version)"
git --version
```

### When the engine changes

1. Prepare identical synthetic data on the old and new versions. Use an isolated two-node fixture. Record each successful request ID and value on A independently, then read the result on B.
2. Change one condition at a time. Disconnect replication. Classify each request as rejected, acknowledged or uncertain. Keep B in its current role and never redirect writes automatically.
3. [Compare request records](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/reconciliation.md) with both nodes. Check roles, gaps and duplicates. Restore to a clean location and check again even when both health checks pass.
4. Before a rollback, confirm storage compatibility and rehearse a restore. Never point an older server at an upgraded data directory on the assumption it can read it. For mixed PostgreSQL versions check the [schema copy direction](https://github.com/fjvbn2003/pgduet/blob/d74633660f4ecbe3fd4bf659d893af1697ab3def/docs/versions.md). When copying from newer to older is refused, test with separately prepared schemas.

### Reporting a compatibility problem

Follow the [contribution guide](https://github.com/fjvbn2003/duet-lab/blob/main/CONTRIBUTING.md). Include the tool revision, both engine versions and platforms, a minimal input, expected and observed results and any differences after recovery. Keep credentials and customer data out of examples. [Report security issues privately](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md).

---

[Choose one of 12 tools](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool) · [Install and roll back](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout)
