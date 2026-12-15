# Why did only one of two caught-up mirrors keep message 2?

[한국어](mirrors.ko.md) · [All twelve comparisons](compare.md#natsduet) · [Interactive comparison](https://fjvbn2003.github.io/duet-lab/compare.html?tool=natsduet&lang=en)

**Message 2 had arrived on B before the interruption.** Message 4 was
published and deleted while B was down. Both mirrors reached sequence 6
and reported zero lag, but they returned different messages.

| Stream | Sequences read | Reported mirror lag |
| --- | --- | --- |
| A source | 1, 3, 5, 6 | n/a |
| B existing mirror | 1, 2, 3, 5, 6 | 0 |
| B mirror created after restart | 1, 3, 5, 6 | 0 |
| B reviewed replay | 1, 2, 3 | n/a |

[JetStream mirrors have independent retention.](https://docs.nats.io/learn/jetstream/mirrors-and-sources)
Start with a mirror when continuous delivery and automatic catch-up matter.
The retained copy of message 2 can help recovery. If a deletion must reach
every store, verify it in each store. The [`StreamSourceInfo.Lag` field](https://github.com/nats-io/nats-server/blob/v2.15.3/server/stream.go)
alone cannot answer either question.

[natsduet](https://github.com/fjvbn2003/natsduet/blob/029f085d8861ae487ac38e8cfd9a1a8e4629b727/README.md)
suits a small, isolated stream with contiguous sequences starting at 1.
An operator can approve just the missing suffix after checking the shared
prefix. Preserving the first three messages here also meant forgoing 5
and 6. That restriction can rule it out for streams with routine deletion
or expiry.

## Reproduce the interruption

1. Run two NATS 2.15.3 servers in separate JetStream domains. Each stream
   uses file storage, one replica and limits retention. Only the mirror
   account on B has a [leaf connection](https://docs.nats.io/learn/topologies/leaf-nodes).
   Block direct forwarding of `orders.>` in both directions. Put the
   reviewed replay in another account on B.
2. Publish 1–3 on A and read the acknowledgements. Read all three from
   the existing mirror on B. Verify that the reviewed stream is empty
   before approval, then approve, copy and verify the three messages.
3. Stop the B server, preserving its disk. A acknowledges 4 and 5.
   Delete 2 and 4 on A, then publish 6 and read its acknowledgement.
4. Restart B and wait for the existing mirror to reach 6. Create a new
   mirror there. Read each sequence, subject and body, compare the count
   with the stream state, then query the lag of both mirrors. Both servers
   respond, but `natsduet check` reports `source_invalid`. Generating a new
   plan and applying the old approval both fail.
5. Stop A and read all three streams on B again. Audit the replay against
   the digest saved for messages 1–3. A match says nothing about messages
   4–6 or the positions of consumers.

```sh
# Check the three recordings below without networking or servers.
python3 -m duet_lab.nats_control

# Start and remove two local Docker services in a disposable lab.
python3 -m duet_lab.nats_control --record new-mirrors.json
```

The live drill pins the image and client bytes in the [test source](../duet_lab/nats_control.py).
Use a local Docker socket and a new output path. The drill generates
temporary credentials and publishes only loopback client ports. It accepts
no production endpoints or credentials. For an offline run preload the image,
unpack the [reviewed tool bundle](bundle.md) and append
`--bundle-dir DIR --expect-sha256 SHA256`.

## Scope of the three runs

The table matched on [macOS with Docker](../examples/mirrors.json),
[Ubuntu with Docker](../examples/mirrors.linux.json) and
[two Rocky Linux VMs on separate physical hosts with rootless Podman](../examples/mirrors.guests.json).
The VMs used the same sequence of operations, a WireGuard link and SSH tunnels
for the clients. The local command above runs only the Docker bridge trial.

We did not test loss of B's disk, a hard kill, consumer redelivery, other
retention policies or throughput here. No writer changed roles. For recovery,
reconcile a separately retained publisher log and deletion history. Check the
processing state of each consumer. See [signed receipt checks](signed-window.md).
