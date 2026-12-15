[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool-KO)

## Choose one of 12 tools

Select an engine for a recorded failure and success, or a project for its source and commands. [Compare the existing options](https://fjvbn2003.github.io/duet-lab/compare.html?lang=en) for your requirement.

### Service pairs

| Engine | Try this | Avoid this use or assumption |
| --- | --- | --- |
| [PostgreSQL](https://fjvbn2003.github.io/duet-lab/tools.html?tool=pgduet&lang=en) · [pgduet](https://github.com/fjvbn2003/pgduet) | Review the row retained after a logical conflict | Balances where both debits must count |
| [MariaDB](https://fjvbn2003.github.io/duet-lab/tools.html?tool=mariaduet&lang=en) · [mariaduet](https://github.com/fjvbn2003/mariaduet) | Distinguish receipt from readable data | Treating two writable sites as consensus |
| [Valkey](https://fjvbn2003.github.io/duet-lab/tools.html?tool=valkeyduet&lang=en) · [valkeyduet](https://github.com/fjvbn2003/valkeyduet) | Rehearse lag, refusal and a manual switch | Assuming a responsive replica has the last write |
| [ClickHouse](https://fjvbn2003.github.io/duet-lab/tools.html?tool=clickduet&lang=en) · [clickduet](https://github.com/fjvbn2003/clickduet) | Check uncertain inserts and replicated parts | Repeating an insert after every timeout |
| [etcd](https://fjvbn2003.github.io/duet-lab/tools.html?tool=etcdduet&lang=en) · [etcdduet](https://github.com/fjvbn2003/etcdduet) | Compare a voter and a learner at one revision | Expecting a learner to elect itself |
| [SeaweedFS](https://fjvbn2003.github.io/duet-lab/tools.html?tool=weedduet&lang=en) · [weedduet](https://github.com/fjvbn2003/weedduet) | Compare a fresh heartbeat with actual file bytes | Restoring a file without checking for a deletion |

### Backup and transfer

| Engine | Try this | Avoid this use or assumption |
| --- | --- | --- |
| [SQLite](https://fjvbn2003.github.io/duet-lab/tools.html?tool=sqliteduet&lang=en) · [sqliteduet](https://github.com/fjvbn2003/sqliteduet) | Bind an authenticated snapshot to a fresh request | Arbitrary points between snapshots |
| [CouchDB](https://fjvbn2003.github.io/duet-lab/tools.html?tool=couchduet&lang=en) · [couchduet](https://github.com/fjvbn2003/couchduet) | Review documents and attachments, stop on conflicts | Propagating every deletion and revision |
| [NATS JetStream](https://fjvbn2003.github.io/duet-lab/tools.html?tool=natsduet&lang=en) · [natsduet](https://github.com/fjvbn2003/natsduet) | Check the existing prefix before replaying a suffix | Gaps or consumer state recovery |
| [S3](https://fjvbn2003.github.io/duet-lab/tools.html?tool=s3duet&lang=en) · [s3duet](https://github.com/fjvbn2003/s3duet) | Fill missing keys in a small immutable archive | Preserving versions, delete markers and ACLs |
| [OCI](https://fjvbn2003.github.io/duet-lab/tools.html?tool=ociduet&lang=en) · [ociduet](https://github.com/fjvbn2003/ociduet) | Copy a reviewed multi-platform image by digest | Transferring every signature and attestation |
| [Git](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet&lang=en) · [gitduet](https://github.com/fjvbn2003/gitduet) | Fast-forward branches and refuse moved tags | Backing up LFS payloads or hosting metadata |

### Three decisions

- For a payment ledger, evaluate PostgreSQL with one writer and synchronous replication first. Decide whether a commit may wait while B is unreachable. Check the [actual transaction settings](https://github.com/fjvbn2003/duet-lab/blob/main/docs/postgres.md).
- To replicate deletions, consider a full Git mirror. To retain destination branches and refuse a changed tag, review `gitduet`.
- To find an order created and deleted between two SQLite snapshots, compare the [Litestream restore points](https://github.com/fjvbn2003/duet-lab/blob/main/docs/sqlite.md).

The [comparison notes](https://github.com/fjvbn2003/duet-lab/blob/main/docs/compare.md) distinguish measured behavior from descriptions based on upstream documentation.

---

[Restore two orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) · [Check versions before an upgrade](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions)
