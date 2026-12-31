[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer-KO)

## Restore SQLite across hosts

Back up orders 42 and 43 on A and restore them to a fresh file on B. First, try the wrong request ID. Even a valid snapshot should fail this check, so an old backup cannot pass for today’s copy. A keeps serving writes.

### Prepare two accounts

- Use dedicated unprivileged accounts on two disposable hosts with synthetic data. [Select the same reviewed client](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout) on both and make `sqliteduet` 0.2 or later available at `$HOME/bin/sqliteduet`. Each host needs Python 3.9+ with SQLite 3.31+. B also needs OpenSSL.
- Use Bash, Python 3.9+ and SSH on the operator workstation. Configure `duet-a` and `duet-b` as SSH aliases for **different** hosts. Verify both host keys and accounts first. Synchronize the clocks and check that login scripts write nothing to stdout.
- Run all four blocks **one at a time** in Bash on the workstation. The remote shells should start in their home directories. Stop on any unexpected result.

### 1. Create a single-use exercise key

Generate 32 random bytes in workstation memory. Send the same key over SSH to both accounts. Setup stops if `~/duet-order-drill` already exists on a host. Use the key and data only for this exercise.

```sh
python3 -I - <<'PY'
import secrets, subprocess
key = secrets.token_bytes(32)
for host in ("duet-a", "duet-b"):
    init = """set -eu
    umask 077
    test -x "$HOME/bin/sqliteduet"
    mkdir "$HOME/duet-order-drill"
    cd "$HOME/duet-order-drill"
    cat >receipt.key
    test "$(wc -c <receipt.key)" -eq 32"""
    subprocess.run(["ssh", "-T", host, init], input=key, check=True)
PY
```

### 2. Ask B for a fresh request and send the snapshot from A

B generates a challenge. A authenticates it with the snapshot metadata. The `A sha256` line skips the first line of the stream, which holds the receipt, and hashes the **database bytes**. This tiny example reads the entire payload into memory.

```sh
(
  set -euo pipefail
  ssh -T duet-a 'set -eu; cd "$HOME/duet-order-drill"; python3 -I -' <<'PY'
import sqlite3
db = sqlite3.connect("orders.db")
with db:
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
    db.execute("INSERT INTO orders VALUES (42), (43)")
db.close()
PY
  request=$(ssh -T duet-b 'set -euC; cd "$HOME/duet-order-drill"
    openssl rand -hex 32 >request.hex
    cat request.hex')
  [[ $request =~ ^[a-f0-9]{64}$ ]] || exit 1
  ssh -T duet-a "set -euC; cd duet-order-drill
    ~/bin/sqliteduet snapshot orders.db --out - --pair demo-orders \
      --key-file receipt.key --challenge '$request' >snapshot.frame"
  ssh -T duet-a 'cd "$HOME/duet-order-drill" && python3 -I -' <<'PY'
import hashlib
with open("snapshot.frame", "rb") as frame:
    frame.readline()
    print("A sha256", hashlib.sha256(frame.read()).hexdigest())
PY
  ssh -T duet-a 'cat "$HOME/duet-order-drill/snapshot.frame"' |
    ssh -T duet-b 'set -eu; cd "$HOME/duet-order-drill"
      "$HOME/bin/sqliteduet" receive --out copy.db --pair demo-orders \
        --key-file receipt.key --challenge "$(cat request.hex)" \
        --max-age-seconds 600'
)
```

Record A's digest separately and compare it with the `sha256` returned by B. Confirm the order list and recovery point separately. This example gives you 600 seconds from the start of the snapshot to restore.

### 3. Check the snapshot against a different request

**Expect this one block to fail.** A new challenge should yield `receipt identity, size or format is invalid` with exit code 1. Stop on any other result, including success. Keep the original `request.hex`.

```sh
ssh -T duet-b 'set -eu; cd "$HOME/duet-order-drill"
  other=$(openssl rand -hex 32)
  "$HOME/bin/sqliteduet" verify copy.db --pair demo-orders \
    --key-file receipt.key --challenge "$other"'
```

### 4. Restore the reviewed bytes to a new file

After approving this recovery point, set the Bash variable `APPROVED_DB_SHA256` on the workstation to the **64 lowercase hex characters you recorded on A**. Run `read -r APPROVED_DB_SHA256` and paste just the digest on one line. The client tar has a separate digest. Avoid automatically filling the variable from B.

```sh
(
  set -euo pipefail
  digest="${APPROVED_DB_SHA256:?approved database digest required}"
  [[ $digest =~ ^[a-f0-9]{64}$ ]] || exit 1
  ssh -T duet-b "set -eu; cd duet-order-drill
    ~/bin/sqliteduet restore copy.db --out candidate.db --pair demo-orders \
      --key-file receipt.key --challenge \"\$(cat request.hex)\" \
      --expect-sha256 '$digest' --max-age-seconds 600"
  ssh -T duet-b 'cd "$HOME/duet-order-drill" && python3 -I -' <<'PY'
import sqlite3
db = sqlite3.connect("file:candidate.db?mode=ro", uri=True)
print(db.execute("SELECT id FROM orders ORDER BY id").fetchall())
db.close()
PY
)
```

Look for `[(42,), (43,)]` on the last line. Keep B's `candidate.db` offline. [Reconcile later writes](https://github.com/fjvbn2003/duet-lab/wiki/Verify-data) against the application ledger.

### After the exercise

After review, inspect the exercise key and synthetic files in `~/duet-order-drill` on both hosts. Remove only those dedicated exercise directories. Run `unset APPROVED_DB_SHA256` on the workstation. If interrupted, check both sides before starting over with fresh directories and a new request.

[Operational example for two hosts](https://github.com/fjvbn2003/sqliteduet/blob/bd1063e3334ea434763bd210501bb4c87934dc4a/README.md)

### The transfer stopped after `copy.db` appeared

Look for `copy.db.duet.json` on B. The two files appear in sequence. When we stopped the transfer between them, orders 42 and 43 were readable and `PRAGMA integrity_check(1)` returned `ok`. But `check` reported `receipt_invalid` and `restore` created no file.

The drawing and film show RC2. `B.db` is `copy.db` in the exercise. Here, exit code 0 means success and 1 means failure.

[![Both orders were visible, but restore refused the file without a receipt. Only the third run restored both orders.](https://fjvbn2003.github.io/duet-lab/interrupted.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#SQLite-stop)

- **Database only.** Don’t write a receipt or reuse one. Check the source, then request a fresh backup with a new challenge and path.
- **Both files.** Verify with the original key and challenge. Check the approved digest, restore to a new path and compare the rows with orders the app accepted. The restored `candidate.db` has no receipt of its own.
- **A hidden directory remains.** In RC2 we read both orders from `.sqliteduet-*/image`. Once `B.db` appeared, both names pointed to the same file. Leave them untouched. Check the job has ended and protect both paths. For `--out -`, check the temporary directory on A too.

[Compare three copies](https://fjvbn2003.github.io/duet-lab/backup.html?lang=en) · [36-second film](https://fjvbn2003.github.io/duet-lab/clips/backup.en.mp4) · [Captions](https://fjvbn2003.github.io/duet-lab/clips/backup.en.vtt) · [Transcript](https://github.com/fjvbn2003/duet-lab/blob/main/docs/clips/backup.en.md) · [Reproduce the experiment](https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite_stop.py) · [Results for three builds](https://github.com/fjvbn2003/duet-lab/blob/main/examples/sqlite-stop.json)

The RC2 ZIP predates this example. Place a [current checkout](https://github.com/fjvbn2003/duet-lab) named `duet-lab` beside the extracted RC2 `Duet` directory. In `duet-lab`, run `python3 -I -B examples/sqlite_stop.py ../Duet/sqliteduet/bin/sqliteduet`. All three clients report `0.2.0`. [Check your file](https://fjvbn2003.github.io/duet-lab/backup.html?lang=en#version-en) by hash.

The script sends `SIGTERM` and `SIGHUP` to its own `snapshot` and `receive` processes using a temporary DB. Look for `"runs": 12` across the three stops. Build `775bdcea` removed the working directory and kept any published `B.db`. We did not test `SIGKILL`, power loss or disk failure.

---

[Install and roll back](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout) · [Decide when to resume writes](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)
