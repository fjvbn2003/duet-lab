[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills-KO)

## 12 illustrated recovery cases

[Play the first restore](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1). At step 3, the source has two orders and the restored file has one. The integrity check returned `ok`.

### Practise handing over a shift

A runs RC2. B has the new tools. Did someone just update B or roll back A? Open [Shift notes](https://fjvbn2003.github.io/duet-lab/shift.html?lang=en). Write down the next step before choosing **Read the change log**. If you picked different steps, find the two entries that led you there.

Continue with order 43, a connection that bypassed the proxy, file 28 and a payment receipt. Open **Test conditions and data** for the measurements behind each drawing. Save the workbook for offline use or print the questions and answers on separate sheets.

### What happened to order 43

The exercise runs `SELECT id FROM orders ORDER BY id`. The sample table stores only order IDs.

| Event | Source A | Restore B | Finding |
| --- | --- | --- | --- |
| Order 43 arrives after the first snapshot | 42, 43 | 42 | Order 43 arrived too late for the first snapshot. |
| The old snapshot is offered for a new request | 42, 43 | 42 | The request IDs differ. Verification fails. |
| A fresh snapshot is restored to another path | 42, 43 | 42, 43 | Both order IDs now match. |

A sound file can be too old for your recovery point. For real orders, also compare amounts and status against the requests the application accepted.

### Results by experiment

Each link opens at the point where the records diverge. Select **1** to see the initial state or **Outcome** to see what followed. The GIF plays the four steps in one pass.

| Experiment | Event | Observation |
| --- | --- | --- |
| [SQLite](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/sqliteduet.gif) | Order 43 arrives after a snapshot | One order in the first restore, both in the second |
| [PostgreSQL](https://fjvbn2003.github.io/duet-lab/flow.html?tool=pgduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/pgduet.gif) | A commits v2 | An immediate read on B returns v1 |
| [MariaDB](https://fjvbn2003.github.io/duet-lab/flow.html?tool=mariaduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/mariaduet.gif) | The SQL thread pauses | Two receipts, yet the last row on B still reads v1 |
| [Valkey](https://fjvbn2003.github.io/duet-lab/flow.html?tool=valkeyduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/valkeyduet.gif) | A accepts 128 SETs | Only 64 keys on B after A stops |
| [ClickHouse](https://fjvbn2003.github.io/duet-lab/flow.html?tool=clickduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/clickduet.gif) | Error 319 during an insert | A already has row 2 before any retry |
| [etcd](https://fjvbn2003.github.io/duet-lab/flow.html?tool=etcdduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/etcdduet.gif) | A stops two seconds after a link cut | The learner holds 259 of 487 acknowledged writes |
| [SeaweedFS](https://fjvbn2003.github.io/duet-lab/flow.html?tool=weedduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/weedduet.gif) | Transfers resume | Heartbeats return with 28 files still missing on A |
| [Git](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/gitduet.gif) | A drops retired | A mirror deletes the branch on B. gitduet keeps it. |
| [CouchDB](https://fjvbn2003.github.io/duet-lab/flow.html?tool=couchduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/couchduet.gif) | A deletes an invoice | Native replication deletes it on B. couchduet keeps it. |
| [NATS JetStream](https://fjvbn2003.github.io/duet-lab/flow.html?tool=natsduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/natsduet.gif) | Two mirrors report zero lag | Only the original mirror has message 2 |
| [S3](https://fjvbn2003.github.io/duet-lab/flow.html?tool=s3duet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/s3duet.gif) | One key conflicts | rclone adds another key. s3duet holds the whole batch. |
| [OCI registry](https://fjvbn2003.github.io/duet-lab/flow.html?tool=ociduet&lang=en&step=3) · [GIF](https://fjvbn2003.github.io/duet-lab/animations/ociduet.gif) | A tag moves from D1 to D2 | Copying D1 by digest leaves the tag on B at B0 |

### Reading the two sides

A and B identify the two copies. In the SQLite exercise they are files on one computer. In the 100-file SeaweedFS exercise above, B sends files to A. The first etcd diagram counts votes. Later diagrams count client writes.

Arrows show the direction of a copy. A cross marks a blocked transfer, a question mark an unknown value and a pause symbol a hold. Seeing two equal values is insufficient to reopen writes.

Next, [restore both backups](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) and fill in the [team worksheet](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=en). Keep real request IDs and data in internal records. If you cannot demonstrate that the old write path is closed, [hold writes](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions).

### How much could B read after a restart?

This time A sent twelve files to B. [Compare the two interruptions](https://fjvbn2003.github.io/duet-lab/scans.html?lang=en). Pause before the first read. If we kill A before any test filenames appear in its log, would you expect B to read the same files in both trials?

In one trial B read two files. In the other it read twelve. The second read confirmed each result. [Try a stop request instead](https://fjvbn2003.github.io/duet-lab/scans.html?lang=en&mode=stop&step=2). With sync paused, A exited with code 0. Which files were still missing on B?

Choose **Print** for three questions on the first page and the recorded results on the second. **Save offline** keeps the exercise in both languages.

### Order 2 goes to A and order 3 goes to B

[Replay a manual PostgreSQL handoff in eight steps](https://fjvbn2003.github.io/duet-lab/route.html?lang=en). In step five, compare the server with the write grant to the one selected by the proxy. Where does a new connection go?

The numbers in the picture are order IDs. The five batches of 35 connection attempts used a separate table. [Recorded results](https://github.com/fjvbn2003/duet-lab/blob/main/examples/approved_route/observed.json) include both order lists for each version.

### Offline reading and printing

- The drawings reconstruct public experiments. Playback never contacts your servers or changes routing. Your answer stays in memory and is never submitted.
- Copy the address to share the tool, language and step. With focus on a playback control, use the arrow keys to move or Escape to pause. The system setting to reduce motion disables packet movement.
- Choose **Save offline** below the exercise and open the downloaded file in a browser. The [same HTML file](https://github.com/fjvbn2003/duet-lab/blob/main/docs/flow.html) is in the repository. Linked material needs a full checkout or a connection. With scripting disabled, you can read all steps and explanations in both languages.
- Choose **Print** at the top for the current case or **Print all 12 cases** at the bottom for the current language. Each printed diagram shows the decision point. The published v0.1.0-rc.2 kit predates this page.

---

[Restore two orders](https://github.com/fjvbn2003/duet-lab/wiki/First-restore) · [Choose one of 12 tools](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool)
