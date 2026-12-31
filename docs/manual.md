# When can B take writes?

[한국어](manual.ko.md) · [Practice four decisions](https://fjvbn2003.github.io/duet-lab/manual.html) · [Six sets of observations](../examples/handovers.json)

A stops responding. B reads yesterday's order. Did A fail, or can the two
hosts simply no longer talk? B cannot tell by itself. **Pause writes and
keep B in its current role.** A timeout, a passing health check or a
successful restore cannot authorize the switch.

This guide assumes exactly two service nodes. The operator owns routing.
The exercise runs entirely in the browser. It neither contacts the hosts
nor generates a promotion command. Open [manual.html](manual.html) from a
checkout to rehearse offline. Press Tab to move and Enter to choose an
answer. Switching languages preserves the current decision.

See [the interrupted writer drill](isolated-writer.md) for the case where
the former writer actually stops before an application handover. All three
survivors lacked ten requests despite responding to reads.

[When A returned](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=4), A still had
the app grant. All 35 attempts to connect through the proxy closed.
[This HAProxy example](../examples/approved_route/README.md) keeps the route closed after a detected failure.
You must stop direct database sessions separately.

## No app connections, one order still pending

After you confirm that both hosts reject new writes, check the work that
started earlier. A prepared transaction can outlive the connection that
created it. At the third decision in the [operator drill](https://fjvbn2003.github.io/duet-lab/manual.html?engine=mariadb&lang=en),
keep both writers closed and compare these cases.

- In **PostgreSQL**, [order 2 committed after the app disconnected](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#prepared-en).
  Use the actual login when checking [remaining sessions and prepared transactions](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md).
- In **MariaDB**, [each copy reported one pending transaction](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en).
  [Comparing the identifiers](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.md) showed
  it was the same order. Counts alone tell you neither identity nor outcome.

Both options were added after RC2. Run `check --help` on the installed
tool before using the commands below. **Keep both writers closed** if the
option is missing or the result is unclear. Find the original decision
in the coordinator’s log, follow its recovery procedure and check both
hosts again. Even a count of zero cannot distinguish commit from rollback.
Reconcile the orders with client receipts. Keep identifiers out of public issues.

## Before the incident

1. Name the service owner, the operator with independent access to each
   host and the person authorized to accept a loss. Set a loss budget and
   a time objective using the application's needs. Test those objectives
   separately under realistic load.
2. Inventory the actual client paths. Include stale DNS records, pools,
   queue consumers, jobs, administrative accounts and direct storage APIs.
   Test that a formerly authorized client can be denied. Keep an
   independent control path to stop a host and prevent a restart.
3. Segregate replication from client traffic. Authenticate peers, encrypt
   the link, restrict ingress to the intended processes, and test both
   allowed and denied connections. A [disposable WireGuard example](#private-link-for-a-drill)
   follows below. Test a guest reboot, including service startup order.
4. Keep independent historical backups and client receipts. Restore onto
   isolated storage and check a closed batch against those receipts.
   Two replicas can lose the same operation. [Practice with four receipts](restore.md).

## Choose the correct procedure

Use the row for your engine. Confirm the installed version, local settings
and supervisor policy before using a command. The first three exercises
start with a stopped A. The other three require management access to
**both** hosts and a period when neither side accepts application writes.

| Engine | Condition to check before opening B | Rehearse |
| --- | --- | --- |
| [Valkey](https://github.com/fjvbn2003/valkeyduet/blob/main/docs/recovery.md) | Verify A is off, check replication history, ID and offset. Return A privately with no published ports. | [Replica](https://fjvbn2003.github.io/duet-lab/manual.html?engine=valkey) |
| [etcd](https://github.com/fjvbn2003/etcdduet/blob/main/docs/recovery.md) | Check cluster, member, generation and revision on the surviving learner. Preserve the old data before rejoining. | [Learner](https://fjvbn2003.github.io/duet-lab/manual.html?engine=etcd) |
| [ClickHouse](https://github.com/fjvbn2003/clickduet/blob/main/docs/recovery.md) | Review Keeper generation, log positions, replication queues and table data. Keep the old Keeper isolated. | [Follower](https://fjvbn2003.github.io/duet-lab/manual.html?engine=clickhouse) |
| [PostgreSQL](https://github.com/fjvbn2003/pgduet/blob/main/docs/operations.md#one-application-writer) | Remove application write grants on both. Run `pgduet check --app-role orders_app --writer none --check-drain --json` with the real role name. Check grants, owners and privileged routines. | [Role grants](https://fjvbn2003.github.io/duet-lab/manual.html?engine=postgres) |
| [MariaDB](https://github.com/fjvbn2003/mariaduet/blob/main/docs/operations.md#one-application-writer) | Start both with `--read-only`. On each host, confirm the app cannot INSERT and check for pending work with `mariaduet check --writer none --check-xa --json`. Exclude [accounts with bypass privileges](https://mariadb.com/docs/server/ha-and-performance/standard-replication/read-only-replicas). | [Read-only restart](https://fjvbn2003.github.io/duet-lab/manual.html?engine=mariadb) |
| [SeaweedFS](https://github.com/fjvbn2003/weedduet/blob/main/docs/s3.md) | Restrict clients to the S3 gateway. Revoke old keys and verify signed PUT and DELETE fail with the read-only keys. Retain only the peer and host paths to the writable filers. | [Key rotation](https://fjvbn2003.github.io/duet-lab/manual.html?engine=seaweedfs) |

These controls require configuration. A dual-writer installation or an
unrestricted filer stays writable until its access paths change. For the
SQL and S3 exercises, stop if A cannot be controlled. A successful query
on B alone cannot establish that A has stopped accepting writes.

## During the incident

1. **Freeze.** Disable retries and drain in-flight transactions. Record
   successful receipts and ambiguous requests separately. Block traffic
   to A and B, including from existing connections. Preserve logs and
   independent backups. Keep any highly privileged recovery login away
   from the application.
2. **Prove isolation.** For a lost writer, use a separate power or
   management channel. Verify identity, stopped state, absence of an
   active instance and protection against restart. Test from the client
   path. In [KubeVirt](https://kubevirt.io/user-guide/compute/run_strategies/)
   the drill checked the VM, its instance and launcher. If a worker is
   unreachable, disappearance from the API cannot prove that its guest is
   powered off. Obtain independent confirmation or keep service paused.
   For a planned application switch, verify denials on both hosts as
   the actual login. Check existing sessions and new connections.
3. **Reconcile.** Preserve the originals. Check source identity, age,
   replication state and application invariants on an isolated copy. When
   both exports exist, [compare the client journal, A and B](reconciliation.md)
   for one closed window. Exit 1 means discrepancies and exit 2 means
   unusable evidence. Stop on either. With only B available, record any
   missing evidence and determine the loss from other independent sources.
   A missing export can never count as a match.
4. **Decide.** If isolation, data coverage or approval is uncertain, leave
   writes closed. For Valkey, etcd and ClickHouse review `promote --plan`
   on B. Recheck the fence immediately before a named operator confirms
   the current plan. The one-use code expires after five minutes. A
   `--peer-fenced` reference records the operator's attestation. It cannot
   switch off A. Use the linked engine procedure and record any explicitly
   accepted loss. For SQL or S3, grant only B the required rights after
   both sides have caught up and passed the comparison.
5. **Reopen gradually.** Keep A blocked. Test one unique business-safe
   operation on B and read it back before directing traffic. Check the
   denial on A from the client path. Watch errors, duplicates and new
   acknowledgements. Rejoin A under B using the engine procedure with
   traffic still excluded from A. Repeat the comparison after rejoin.
   MariaDB's tested read-only restart closes B again. Recheck after
   every restart.

If B has accepted even one new write, routing back to the old disk can
lose that write. Pause again, preserve both histories and reconcile.
Do not start old containers directly or clear storage to retry a failed step.

## Record the decision

Copy this into a private incident record. Omit credentials, confirmation
codes, raw payloads and personal data. Record an explicit hold when a
check cannot be completed.

| Field | Evidence to retain |
| --- | --- |
| Window and owner | UTC start, service, versions, expected writer, incident and responsible names |
| Pause | Last acknowledgement ID, unknown outcomes, pools and jobs drained |
| Isolation | Independent verification, method, host identity, time, restart prevention and client refusal |
| Data | Candidate ID, version or offset, backups, restore checks, exact coverage, exceptions and owner decision |
| Change | Operator approval time, intended action, applied settings and first successful test ID |
| Follow-up | Return of A, denied writes on A, matching samples, business reconciliation and remaining risk |

## Private link for a drill

Use **two disposable Linux hosts** with root access, wireguard-tools and
iproute2. First reserve an unused interface, port, tunnel addresses and
private directories. Allow UDP 51820 only between the two underlying peer
addresses. Keep a separate management connection and deny client access to
the replication ports. See the [WireGuard quick start](https://www.wireguard.com/quickstart/).

Run as root on each fresh host. Stop on a command failure. Transfer only
the public keys over an authenticated channel and verify the peer's key
independently. Place it in `/run/duet-drill/peer.pub` on the opposite host.

```sh
(
  set -eu
  umask 077
  mkdir /run/duet-drill
  cd /run/duet-drill
  wg genkey > private
  wg pubkey < private > local.pub
  cat local.pub
)
```

On A, replace the documentation address with B's reachable underlay
address. On B, swap `self` and `peer` and use A's underlay address.
Use a non-overlapping pair of private tunnel IPs. Verify the route and a
fresh handshake in both directions before connecting a service.

```sh
(
  set -eu
  self=10.52.0.1
  peer=10.52.0.2
  endpoint=192.0.2.2
  cd /run/duet-drill
  ip link add dev duetwg0 type wireguard
  wg set duetwg0 private-key private listen-port 51820 \
    peer "$(cat peer.pub)" allowed-ips "$peer/32" endpoint "$endpoint:51820"
  ip address add "$self/32" dev duetwg0
  ip link set dev duetwg0 mtu 1320 up
  ip route add "$peer/32" dev duetwg0
  ip route get "$peer"
)
```

After configuring **both** ends, run `ping -I duetwg0 -c 3 10.52.0.2`
on A and the reverse on B if ICMP is permitted. Inspect
`wg show duetwg0 latest-handshakes` on both. Bind services to the
protected path and test that other interfaces cannot reach them. Check
container-published ports from an untrusted test client as well. The
[Docker port publishing guide](https://docs.docker.com/engine/network/port-publishing/)
explains how bindings affect reachability.

This example is temporary. It changes no startup units and keeps the keys
in `/run`. Stop the disposable services before removing only the interface
you created with `ip link delete dev duetwg0`. Remove the two public files
and private key from the drill directory and then remove the empty
directory. Rehearse secure key provisioning and safe boot order separately
before considering a persistent deployment.
