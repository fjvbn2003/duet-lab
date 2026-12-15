# Did a second click reserve stock twice?

[한국어](reservations.ko.md) · [Reservation SQL](../examples/reservations.sql) · [PostgreSQL policies](postgres.md) · [Try the five requests](https://fjvbn2003.github.io/duet-lab/orders.html?lang=en) · [Evidence from macOS](../examples/reservations.json), [Ubuntu](../examples/reservations.linux.json) and [two guests](../examples/reservations.guests.json)

Order `o3` needs three units. The app stops waiting before PostgreSQL replies. If a second click creates a new request ID, does stock decrease again?

**It depends on which identity survives the retry.** With one writable primary, this example remembers a request ID, its order ID, its quantity and the committed ticket. A second request with the same order ID cannot create another reservation. Changing both IDs bypasses both checks. No database can infer the person’s intent from two different orders in this example.

| Request after recovery | SQL result | Extra units reserved |
| --- | --- | ---: |
| Same request, order and quantity | `replayed` with the original ticket | 0 |
| Same request, different quantity or order | `request_mismatch` without a ticket | 0 |
| New request ID, same order | `order_taken` without a ticket | 0 |
| New request and new order, same quantity | `applied` with a new ticket | 3, leaving 1 unit until rollback |

A ticket returned inside an open transaction is provisional. Wait for the transaction outcome. After a timeout, keep both IDs, check the original request and confirm the actual external effects. Never create fresh IDs to make an ambiguous response disappear.

## Reproduce the observations

Run from the repository root. Replay verifies the saved observations, SQL digest, counters and expected results without starting servers. It cannot certify who made a recording.

```sh
python3 -m duet_lab.reservations
python3 -m duet_lab.reservations --replay examples/reservations.linux.json
python3 -m duet_lab.reservations --replay examples/reservations.guests.json
```

Use a dedicated local Docker host for a fresh experiment. The command creates two disposable PostgreSQL instances with a private replication link and no application ports on the host. It needs no Duet client binaries. Add `--local-only` to require the PostgreSQL image pinned in [engines.lock.json](../engines.lock.json) to be available locally. Choose a new filename.

```sh
python3 -m duet_lab.reservations --record new-orders.json
python3 -m duet_lab.reservations --replay new-orders.json
```

## One statement can give no answer

We held the first insert open and verified that a second session was [blocked by the first](https://www.postgresql.org/docs/16/functions-info.html). The first session committed only after observing that lock wait. This common lookup returned **zero rows** to the second session. A later query found `r0`.

```sql
WITH inserted AS (
    INSERT INTO retry_probe VALUES ('r0')
    ON CONFLICT DO NOTHING RETURNING request_id
)
SELECT request_id FROM inserted
UNION ALL
SELECT request_id FROM retry_probe WHERE request_id = 'r0';
```

At [READ COMMITTED](https://www.postgresql.org/docs/16/transaction-iso.html#XACT-READ-COMMITTED), the competing transaction can win the uniqueness check even though the original statement’s snapshot cannot see its row. In [the example function](../examples/reservations.sql), a [VOLATILE function](https://www.postgresql.org/docs/16/xfunc-volatility.html) looks up the existing request in another SQL statement. This relies on retaining immutable accepted requests and using READ COMMITTED. The example rejects a different isolation level.

We raced two calls with the same input. When the first committed, the second returned its ticket. When the first rolled back, the second made the reservation with a different ticket. In each case only one reservation and one pending message survived.

## The reply came after the deadline

The drill uses PostgreSQL 16.16 physical streaming replication with A as the only writer and B as the designated `remote_apply` standby. It exercises a [native alternative to pgduet](compare.md#pgduet) for a workload that needs one order to count once. Never point the example at two independent writable nodes.

1. Start with ten units. The two races leave seven. Cut the replication link and request three units once.
2. Once PostgreSQL reports `SyncRep`, wait another 250 ms for the client result. The observer keeps the same connection open. This models a caller giving up while the transaction is still in flight. No SQL cancellation or duplicate was sent.
3. Both reads still show seven units and two reservations. Restore the link. The original call completes. Verify every request, order, quantity, ticket and outbox reference on both nodes. Only then try the duplicates above.
4. With four units left, ask for five. The example raises `P0002`. Then deliberately reject the next outbox insert with a test constraint (`23514`). Both failed calls leave three reservations, three pending messages and four units on each node. See [PL/pgSQL error handling](https://www.postgresql.org/docs/16/plpgsql-control-structures.html#PLPGSQL-ERROR-TRAPPING).

The two Rocky Linux guests ran on separate Kubernetes workers with rootless Podman and an isolated WireGuard route. Five replication packets were dropped over 2,102 ms. The Docker runs used network disconnects. These observations describe these runs only. Compare with [cancelling a synchronous wait](postgres.md) where a warning accompanied a successful client exit.

## Before adapting this pattern

The [SQL](../examples/reservations.sql) uses a single stock row and one tenant. It keeps the application effect, the ticket and the pending message in one database transaction. It grants no service access. Run it only in a fresh teaching database.

- Scope both IDs to the authenticated tenant. Check all business inputs, including currency, item and destination where relevant. Keep receipts longer than the longest possible retry. This example has no retention policy and records only accepted requests.
- Isolate the old writer before changing roles. Independently [audit acknowledged and uncertain requests](../monitoring/window.md). A lost database history can also lose the duplicate checks.
- No message leaves the database here. A production [outbox relay can deliver a message more than once](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html). Use a stable message identity at the consumer, reconcile external effects and test crashes between sending and acknowledging.
- Check permissions, load, lock waits and error handling for your own schema. The single stock row serializes competing changes. This exercise does not set a throughput target or authorize automatic failover.
