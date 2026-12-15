[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Client-rollout-KO)

## Install and roll back

`deploy` selects the clients for one account. Plan server upgrades and data restores separately. **Stop if roles or replication differ from your expectations.**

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
  "$tools/bin/pgduet" --version
)
```

### One host at a time

- Read the [update and rollback procedure](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md). Use the approved directory from `deploy path`. Verify each client version and run its read-only checks. Confirm replication and write restrictions before proceeding to A.
- After an interruption inspect `status` and `path` again. The switch may have taken effect despite an error. Preserve the evidence if the selection differs.
- Keep the previous Lab, tar and approved digest together. Review the reverse plan with the current and previous digests as `--from` and `--to`. Reverting a client leaves applied SQL and data in place.

---

[Check versions before an upgrade](https://github.com/fjvbn2003/duet-lab/wiki/Engine-versions) · [Restore SQLite across hosts](https://github.com/fjvbn2003/duet-lab/wiki/SQLite-transfer)
