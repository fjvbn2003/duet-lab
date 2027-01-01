[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO)

## Install and roll back

`deploy` selects the clients for one account. Plan server upgrades and data restores separately. **Stop if roles or replication differ from your expectations.**

**Review the proxy separately.** RC2 has no HAProxy example.
An earlier source tree with a `backup` server can redirect traffic to B before anyone reviews the move.
[Check your configuration](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md#check-the-proxy-separately) · [Follow order 2](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=1)

[![A runs RC2 and B runs the new tools at both steps 2 and 4. Check the log for the direction of travel.](https://fjvbn2003.github.io/duet-lab/rollout.en.svg)](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Client-rollout)

**11 passed, 12 trials matched?** In `Duet/duet-lab`, `python3 -B duet-lab doctor --all --evidence ..` can [check pgduet](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md) without `psql`. RC1 and RC2 lack `--all`.

### Prepare a review

1. [Verify the build and digests](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.md) for the ZIP, tool tar and both inventories. Retain the approved record separately.
2. The ZIP excludes service images and credentials. Select a server version and architecture, approve images and arrange certificates separately. Check [per-tool requirements](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md) for your Linux or macOS host.
3. Work in `Duet/duet-lab`. Set the environment variable `APPROVED_SHA256` to the independently approved **duet-tools.tar** digest. Start in a new owner-only local directory.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy stage --root "$root" ../duet-tools.tar --expect-sha256 "$pin"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin"
)
```

`stage` prepares the files. This `switch` command prints a plan. `none` means no version is active. On an existing installation compare `status` with the previous approval.

### Activate only after reviewing the plan

Use this example only for a new installation with `none` selected. Review and approve the target digest and list of tools on **B first**. This step activates clients for the current account. It leaves server write permissions alone. The last command prints the version of the included PostgreSQL tool.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy switch --root "$root" --from none --to "$pin" --apply
  tools=$(python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin")
  printf '%s\n' "$tools"
  "$tools/bin/pgduet" --version
)
```

RC2 and the build we tested both printed `pgduet 0.1.0`. Check the **64 hex digits at the end
of the path** printed just above it. If the approved tar is not active,
`deploy path` fails without printing a path. Stop and compare the `active`
field from `deploy status --json` with the change record.

The same version string can hide a change in the available checks. In the verified directory,
look for `--check-drain` in `bin/pgduet --config /dev/null check --help`.
RC2 predates this option. See [the late order](https://github.com/fjvbn2003/pgduet/blob/main/docs/drain.md) for a query to count
sessions on each side.

For MariaDB, look for `--check-xa` in `bin/mariaduet check --help`.
RC2 also predates this option. [Follow one order on two servers](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en)
and [read the check results](https://github.com/fjvbn2003/mariaduet/blob/main/docs/xa.md).

### What if both hosts still use the old kit?

The output `pgduet 0.1.0` does not tell you whether B has been updated. The files also agree if both hosts still use RC2.

Use `deploy compare`, added after RC2, to check each selection against the approved tar. Confirm the account and install path. Run `deploy status --root "$HOME/duet-clients" --json` separately on A and B. Transfer the two successful outputs to a private folder on the review machine as `a.json` and `b.json`. Record which host and time each came from. Those details are missing from the exports.

From `Duet/duet-lab` in a new `main` build, specify the paths of the two files. Use the **full tar digest** from the approval record for `APPROVED_SHA256`.

```sh
python3 -B duet-lab deploy compare ../duet-tools.tar \
  --expect-sha256 "${APPROVED_SHA256:?approved tar digest required}" \
  --a "$HOME/private/a.json" --b "$HOME/private/b.json" --json
```

- `0` means both reports match. Check live write permissions and replication separately.
- `1` means at least one host differs. Even if `reports_agree` is true, `matches_expected` can be false. Look at the file differences under `nodes.a` and `nodes.b`.
- `2` means an input could not be verified. No comparison result was produced.

[Try the recorded reports](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md#both-servers-print-the-same-version-why-stop) and find the file that B has and A lacks. To review a rollback, use the new Lab with `--rc2`, the verified RC2 tar and its approved digest. The command leaves both hosts unchanged.

[What happens if B’s file carries A’s signature?](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Signed-clients)

### What if both files came from A?

Both `a.json` and `b.json` point to the same archive. The log shows that nobody connected to B.
How would you spot a second copy of A’s file under a different name?

Look at the request and the signer in B’s column.
A previous request or a copy of A’s signature gives exit code 2 even when the archive names match.

Try this in the new kit with OpenSSH `ssh-keygen -Y`. The exercise uses two temporary installations and disposable keys.
It never connects to a server.

```sh
python3 -B examples/signed_rollout.py ../duet-tools.tar \
  "${APPROVED_SHA256:?approved tar digest required}"
```

The four comparisons return `1, 0, 2, 2` in that order.
For a real check, give both hosts the same fresh challenge. Review and sign the output of `deploy capture` on each one.
On the review machine, use `deploy compare-signed` with two distinct trusted public keys and an age limit.
[Follow the collection procedure](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md#what-if-both-files-came-from-a) to check the keys and the origin of the request. Both commands arrived after RC2.

### One host at a time

**Moving from RC2 to a newer build with `pgduet serve`?** Use the newer
Lab for both the update and the rollback. RC2 cannot read a selection that
includes `lib/serve.py`. Check that your proxy can operate without that
probe before returning to RC2.

If A runs RC2 and B runs the new clients, check the last change. If you just
updated B, inspect it before updating A. If you just rolled back A,
check the target digest before rolling back B.
The current selections alone cannot tell you which step comes next.

In our [two-VM trial](https://github.com/fjvbn2003/duet-lab/blob/main/examples/upgrade-rc2.json), B could still restore the new snapshot after
we switched back to RC2. We saw both orders, 42 and 43. The change
covered the client tools. Test any database server downgrade separately.

- Read the [update and rollback procedure](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md). Use the approved directory from `deploy path`. Verify each client version and run its read-only checks. Confirm replication and write restrictions before proceeding to A.
- [If the reply is lost](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#Switch-output), inspect `status` and `path` again. The switch may have taken effect despite an error. Preserve the evidence if the selection differs.
- Keep the previous Lab, tar and approved digest together. Review the reverse plan with the current and previous digests as `--from` and `--to`. Reverting a client leaves applied SQL and data in place.

### Both commands exited with 1. Which host switched?

We tried to update the RC2 clients on [two test hosts](https://github.com/fjvbn2003/duet-lab/blob/main/examples/switch-output.json).
On both, `deploy switch --apply` exited with 1 and returned no JSON.

A stayed on RC2 because another operation held the lock. B selected the new clients but the reader of its output pipe had closed.
If you see `Switch output failed` or lose the reply, **do not repeat the switch**.

Wait for other operations to finish. Use a working terminal, the Lab used for the update, the same account and the same installation root.
Set `APPROVED_SHA256` to the target tar’s full 64-digit digest from the change record.

```sh
(
  set -eu
  root="$HOME/duet-clients"
  pin="${APPROVED_SHA256:?approved tar digest required}"
  python3 -B duet-lab deploy status --root "$root" --json
  python3 -B duet-lab deploy path --root "$root" --expect-sha256 "$pin"
)
```

Check `active` in the status report against the change record. In this trial `path` failed on A and printed a directory only on B.
If either check fails or the results disagree, save the evidence and stop. Check service write permissions separately.

### Both copies say pgduet 0.1.0

We copied the program and SQL from RC2 into the Lab folder. The newer `lib/serve.py` stayed behind. Both copies still report `0.1.0` with `pgduet --version`.

[![An extra lib/serve.py rules out RC2. With a fresh copy the pgduet files match both RC1 and RC2.](https://fjvbn2003.github.io/duet-lab/identify.en.svg)](https://fjvbn2003.github.io/duet-lab/identify.html?lang=en)

[Switch between the three folders](https://fjvbn2003.github.io/duet-lab/identify.html?lang=en) or check a single executable on this device.

For a folder check, run these commands in a [Lab checkout](https://github.com/fjvbn2003/duet-lab) with `identify`. RC1 and RC2 lack this command.
The first line reads a copy containing `../pgduet/bin/pgduet`. The second checks twelve tool directories under `../Duet`.

```sh
python3 -B duet-lab identify pgduet ../pgduet --expect rc2
python3 -B duet-lab identify all ../Duet --checkouts
```

If you see `lib/serve.py (unexpected)`, keep the original folder intact. Extract the verified kit into an empty folder and check again.
A result of `rc1, rc2` means both records have identical files. Compare ClickHouse, etcd and Valkey to tell the kits apart.

[Scope and exit codes](https://github.com/fjvbn2003/duet-lab/blob/main/docs/identify.md) · [Check S3 metadata](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints)

---

[Check versions before an upgrade](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Restore SQLite across hosts](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer)
