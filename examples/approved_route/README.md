# A is back. Can it take the next order?

[한국어](README.ko.md) · [Play from the start](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=1) · [Measurements](observed.json) · [Duet Lab](../../README.md)

We saved order 2 on A, read it back on B and stopped A. When A came back, both servers passed their health checks. We tried two routes with the same app login.

- **Through HAProxy**, all 35 connection attempts ended before the app could write.
- **Directly on A**, an `INSERT` succeeded. We rolled it back immediately.

[![A and B have orders 1 and 2. A still allows writes. The proxy is HELD.](../../docs/route-postgres.en.png)](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=4)

`HELD` covers connections through this proxy. Check any separate database addresses in the app and any workers with open sessions. **Look up an order by ID before retrying it.** The server might have saved it just before the connection closed.

## Try it locally

Already have the installation kit? [Follow order 2 without a proxy](#follow-order-2-from-the-installation-zip).

To follow the [eight steps](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=1) in a browser, choose **Play**. **Save** gives you one HTML file with both languages.

The terminal exercise was added to Duet Lab's `main` after RC2. Run the commands below in the same shell, from the repository root.

### If you already have an HAProxy configuration

Earlier samples for `pgduet` and `weedduet` have a `backup` line that can send
requests to B before an operator reviews the incident. The new examples
start closed and have one application destination. They probe B separately.

Check the paths in the [deployment notes](../../docs/deployment.md). When you
build the full ZIP, the [kit check](../../duet_lab/kit.py) compares `approval.lua`,
`config.py` and both projects’ `examples/routing/haproxy.cfg` against the reviewed
digests. This check leaves previously installed configurations alone.

### Follow order 2 from the installation ZIP

[Verify the download](../../docs/deployment.md) and extract `Duet-offline.zip`.
Run this inside `Duet/duet-lab`. It uses the adjacent `pgduet` directory. This trial
bypasses the proxy, so you can skip the HAProxy and Lua builds. If you have RC2 or
the illustrated guide without `check_prepared.py`, [compare the recorded outcomes](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#prepared-en).

Use a test Mac or glibc Linux host as a regular user with CPython 3.12 (x86-64 or arm64)
and local Docker. Missing Python packages and the PostgreSQL 16.16 image need a network
connection. Do not use a remote Docker context.

```sh
(
  set -eu
  test -f ../pgduet/bin/pgduet
  test -f examples/approved_route/check_prepared.py
  work=$(mktemp -d /tmp/duet-orders.XXXXXXXX)
  printf '%s\n' "$work"
  python3.12 -m venv "$work/env"
  py="$work/env/bin/python"
  "$py" -I -m pip install --only-binary=:all: --require-hashes --no-deps \
    -r examples/approved_route/requirements.txt
  image=postgres@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084
  docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
  "$py" -B examples/approved_route/check_prepared.py --pgduet ../pgduet \
    --major 16 --report "$work/prepared-16.json"
)
```

Look for `[1, 2]` after `commit` and `[1]` after `rollback`. Only two databases run
at once. The example removes the first pair before starting the second, so you should see
`cleaned` twice. The temporary directory on the first line holds the virtual environment
and `prepared-16.json`. Save any report you need, then remove just that directory.

You can stop here and [read why the orders differ](#a-transaction-with-no-app-session).
The next section starts a separate exercise with a proxy.

### Try the proxy first

Use macOS or glibc Linux, Bash, Python 3.9 or newer, a C compiler, make, curl, tar and the system SHA-256 utility. We used Xcode Command Line Tools on macOS.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
work="$(bash examples/approved_route/prepare.sh)" && export PATH="$work/bin:$PATH"
haproxy -vv
python3 -B examples/approved_route/rehearse.py pgduet A
```

Run as a regular user. The [build script](prepare.sh) downloads HAProxy 3.2.31, Lua 5.4.9 and three files from [this pgduet revision](https://github.com/fjvbn2003/pgduet/tree/7c43941ca9c91937f35e6e56a7ef3ead306cbf7b). It checks the hashes and builds in a new temporary directory. Stop if a download or the build fails. Look for `Built with Lua version` and `Lua 5.4.9` in `haproxy -vv`.

If you already have that build of HAProxy, just run the last command for the simulation. [rehearse.py](rehearse.py) runs the real proxy with local stand-ins for the probes and a one-byte echo service. It needs neither Docker nor a database. It cancels a review, opens a connection and checks what happens to that session when the peer goes away and comes back.

```text
HELD   Both checks pass. New connections are still closed.
OPEN   Approved A. The client received A.
HELD   The peer returned. The old session is gone and new ones are blocked.
```

The last line starts with `PASS`. Add `--expiry` to wait another 61 seconds and try an expired reference. Run `python3 -B tests/check_route.py` to exercise A and B for all five tools.

### Place orders on two PostgreSQL servers

Use the `work` directory from the build step, CPython 3.12 and local Docker on a test machine. The requirements file includes hashes for x86-64 and arm64 wheels on macOS and glibc Linux. Run as a regular user with Docker access. The exercise stops if `DOCKER_HOST` or `DOCKER_CONTEXT` overrides are set or the current Docker endpoint is not a local Unix socket.

```sh
python3.12 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -I -m pip install --only-binary=:all: --require-hashes --no-deps -r examples/approved_route/requirements.txt
docker pull postgres@sha256:8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084
"$py" -B examples/approved_route/postgres.py --pgduet "$work/pgduet" \
  --major 16 --report "$work/16.json"
```

The pull names the PostgreSQL 16.16 image by digest and leaves your `postgres:16` tag alone. [postgres.py](postgres.py) never pulls images. You can add `--local-tag` to try an existing `postgres:16` or `postgres:19` image. Its version may differ from the recording.

The test plays the operator's part, including approvals. Keep this script out of automatic recovery jobs.

| Step | Observation |
| --- | --- |
| 1. Start | Order 1, seeded on A, is also on B. The app can write on A. The proxy starts closed. |
| 2. Approve A | The app gets `A` back from the insert for order 2. B has the same order. |
| 3. Stop A | The proxy detects the outage. A direct insert on B fails with privilege error `42501`. |
| 4. Restart A | Health checks pass. The proxy stays closed. We roll back a successful direct insert on A. |
| 5. Move the grant | We briefly approve A again, close the route, revoke writes and check that both servers reject inserts. After comparing orders we grant writes on B alone. The proxy still points to A. |
| 6. Select B | We terminate the proxy for A and start a new one for B. It stays closed. We roll back a direct insert on B. |
| 7. Approve B | The server that accepts order 3 identifies itself as `B`. |
| 8. Compare | We close the route, revoke writes on B and check order IDs and foreign keys on both servers. |

```text
A = B · orders [1, 2, 3] · moves 0 · FK OK
PASS · cleaned
```

Steps 1, 3, 4, 5 and 6 each include 35 connection attempts. That makes 175 closed connections per version. The app got two new orders confirmed, 2 and 3. The separate `moves` table used for connection tests stayed empty on both sides.

Repeat on 19.0 and compare both reports with the [observations behind the drawings](observed.json).

```sh
docker pull postgres@sha256:a3b48114862b375a73475637947e96ac529f8833eb805f85e9b3c7257e5f03e8
"$py" -B examples/approved_route/postgres.py --pgduet "$work/pgduet" \
  --major 19 --report "$work/19.json"
"$py" -B -m handbook.route "$work/16.json" "$work/19.json"
```

`--report` writes a new file after cleanup. Pick fresh names for a second run. The comparison checks server versions, tools, source hashes and all eight results. It allows different local image IDs across platforms.

### Commit after revoking access

[Predict the result before you open the five observations](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#drain-en).

The app inserts order 2 on A. An administrator revokes writes. If the app
now sends `COMMIT` on the original connection, which orders will B show?
Use `work`, `py` and the 16.16 image from above. [This exercise](check_drain.py)
starts a fresh pair and connects directly to the databases.

```sh
"$py" -B examples/approved_route/check_drain.py --pgduet "$work/pgduet" \
  --major 16 --report "$work/drain-16.json"
```

When both copies show order 2, A still has one app connection. It disappears
at step 3 and returns at step 4. Both nodes reject every fresh attempt to insert
order 3 with `42501`. Compare `visible_orders` and `login_sessions` in `stages`
with [the drawing and handoff procedure](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md).
If you also pulled 19.0, repeat with `--major 19` and a fresh report name.

Save the 19.0 run as `drain-19.json` to compare both reports with the [recording](drain.json).

```sh
"$py" -B -m handbook.drain "$work/drain-16.json" "$work/drain-19.json"
```

**Cleanup.** Each run creates and removes two containers (512 MiB limit each) and one dedicated network. There is no option for an existing database address or data directory. If you interrupt a run before `PASS · cleaned`, set `label` to the complete value following `Scratch label` on the first line. Inspect that run with `docker ps -a --filter "label=$label"` and `docker network ls --filter "label=$label"`. Save your reports, check the path with `printf '%s\n' "$work"` and remove only the temporary build folder from this run. The downloaded images remain available.

### A transaction with no app session

[Compare the two outcomes](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#prepared-en).
Ask one person to read the [commit](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&outcome=commit#prepared-en)
and another to read the [rollback](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&outcome=rollback#prepared-en).
Choose **Print all three readings** to compare notes on one sheet. With scripts disabled, select each outcome by hand.

The app inserted order 2 on A, prepared the transaction, then disconnected. We revoked
write access. Another session could still see only order 1 on either server.

| Coordinator decision | App sessions on A | Prepared on A | Orders seen on both servers | `--check-drain` |
| --- | ---: | ---: | --- | --- |
| Waiting | 0 | 1 | 1 | `a_prepared_transactions` |
| Commit, then wait for replication | 0 | 0 | 1, 2 | Pass |
| Roll back on a fresh pair | 0 | 0 | 1 | Pass |

The last two rows come from separate trials. B had no app sessions or prepared transactions
at any reading. The grants check passed each time. A fresh attempt to insert order 3 failed
on both nodes with `42501`. Read the order IDs to see which outcome occurred.

Use `work`, `py` and the 16.16 image from the setup above. The [example](check_prepared.py)
runs the first trial on two new containers, removes them, then creates a fresh pair.
Only these disposable containers start with `max_prepared_transactions=2`.
A second connection from the test app replays a fixed decision. No external transaction
manager takes part.

```sh
"$py" -B examples/approved_route/check_prepared.py --pgduet "$work/pgduet" \
  --major 16 --report "$work/prepared-16.json"
```

Look for `[1, 2]` after `commit` and `[1]` after `rollback`. Check for `cleaned` twice.
If interrupted, use the **last** printed `Scratch label` in the cleanup steps above.
After pulling the 19.0 image, compare both versions against the [recorded results](prepared.json).

```sh
"$py" -B examples/approved_route/check_prepared.py --pgduet "$work/pgduet" \
  --major 19 --report "$work/prepared-19.json"
"$py" -B -m handbook.prepared "$work/prepared-16.json" "$work/prepared-19.json"
```

**During an incident**, [check for outstanding transactions](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md)
and reconcile the transaction manager’s decision with the app’s receipts. Keep the route closed
if the outcome is unknown. Never change a live server’s settings or settle a transaction to match
this demonstration. See [PostgreSQL on prepared transactions](https://www.postgresql.org/docs/current/sql-prepare-transaction.html).

## Making the call yourself

The [configuration generator](config.py) prints text. It leaves running proxies and system files alone. These addresses are examples.

```sh
python3 -B examples/approved_route/config.py pgduet A --a 192.0.2.11 --b 192.0.2.12
```

The output names just one destination. If A becomes unreachable, the proxy never tries B. This exercise requires the checks on **both** servers to pass before approval. Losing either side closes the path to the healthy server too. Decide whether the service can tolerate that interruption.

| Tool | App → server · probe port | Selected server | Peer |
| --- | --- | --- | --- |
| [pgduet](https://github.com/fjvbn2003/pgduet/blob/main/docs/routing.md) | 16432 → 5432 · 8432 | `/health` and `/writer` pass | `/health` passes, `/writer` returns `writer_missing` |
| [mariaduet](https://github.com/fjvbn2003/mariaduet/blob/main/docs/routing.md) | 13307 → 3306 · 8306 | `/health` and `/writer` pass | `/health` passes, `/writer` returns `not_selected read_only` |
| [valkeyduet](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/routing.md) | 16379 → 6379 · 8009 | `/health` and `/primary` pass | `/health` and `/replica` pass |
| [clickduet](https://github.com/fjvbn2003/clickduet/blob/main/docs/routing.md) | 18123 → 8123 · 8124 | `/read` and `/lead` pass | `/read` passes, `/lead` returns `not_lead` |
| [weedduet](https://github.com/fjvbn2003/weedduet/blob/main/docs/routing.md) | 18888 → 8888 · 8889 | `/health` and `/filer` pass | `/health` and `/filer` pass |

A pass is HTTP 200 with `yes`. An expected refusal is HTTP 503 with `no: reason`. The check includes the trailing newline and content length. A missing probe or a different reason for a 503 prevents approval.

- For PostgreSQL, pass the same `--app-role` to both `serve` processes. `writer_missing` means the role lacks a grant on at least one managed table. Check the rest before concluding that all writes are blocked.
- For MariaDB, select the same `--writer 1` or `--writer 2` in both probes and confirm that the peer is read-only. RC2 predates this feature.
- Both SeaweedFS filers can accept writes. Block direct clients separately. Check for workers, admin sessions and additional proxies with all five tools.

### A review reference lasts 60 seconds and works once

Use one dedicated process per tool, bound to `127.0.0.1`. Load [approval.lua](approval.lua) from `/etc/duet-route/approval.lua` once with `lua-load`. The admin socket and all threads must share state. Restrict `/run/duet-route` to the dedicated account with mode `0700`. Keep the admin socket at `0600`. Anyone with access to it has HAProxy admin privileges. Keep it off the network and away from the app.

In an isolated lab, send these commands one at a time to that tool's [HAProxy admin socket](https://docs.haproxy.org/3.2/management.html). A reference provides no authentication.

1. Use `duet hold` to reject new connections and end existing sessions. Stop direct clients and pending retries too.
2. Read `duet status`. An example reply is `HELD pgduet A 192.0.2.11:5432 healthy`. Stop on `unavailable`. Even with `healthy`, compare receipts from the app against both servers by order ID.
3. Check that the other server's write paths are blocked and the selected address and app grants are correct. Enter `duet review`. Read the tool, node and address that follow `REVIEW`.
4. Only if they match, enter `duet approve pgduet A <fresh-reference>`. After `OPEN pgduet A`, send one test order and find its ID on both servers. Close the route with `duet hold` on any discrepancy.

A new review, an invalid approval attempt, expiry, a hold, a detected outage or a process restart invalidates a pending reference. The 60-second deadline applies to the reference. An open route stays open past that deadline.

To switch to B, confirm that the previous process and its sessions have ended, then start a single process for B. This exercise excludes graceful reloads that leave old processes running. If you cannot tell where the last order landed, leave the route closed.

The checks run periodically. An outage between probes, a lost reply or a write that bypassed the proxy needs separate investigation. This example supplies no TLS setup, independent fencing or load-test results. Use the [recovery worksheet](../../docs/manual.md) to plan a separate exercise for your service.
