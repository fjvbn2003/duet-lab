# Contributing to duet-lab

[한국어](CONTRIBUTING.ko.md) · [Branches and releases](BRANCHING.md) · [Security](SECURITY.md)

## A payment missing from both servers

A customer has a receipt. Neither A nor B has the charge. The last column
says `equal`. Before reporting a bug, find the two things it compared.

[Add the receipts to the ledger](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en). Then run these commands in the Lab
root with Python 3.9 or later on Linux or macOS. They use synthetic payments
and need no server.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m unittest discover -s tests -p test_ledger.py -k identical_losses -v
```

Find this line in the first command’s output.

```text
id	client	a	b	nodes
r-003	ack	missing	missing	equal
```

The second command runs [one test with six exceptions](tests/test_ledger.py).
Its equivalent case is `r4`. Only five IDs differ between servers. Find where
[the merge loop](duet_lab/ledger.py) counts `nodes_disagree` and `exceptions`.

For a small extension, give both servers the **same wrong amount** for an
acknowledged ID. Check that both columns say `changed` while the number of
cases to review increases by one. Keep real transactions out of the fixture.

## Editing a page

Edit the [Wiki sources](wiki/) in your fork and [rebuild the searchable guide](handbook/README.md).
You can send a pull request without Wiki access. If the drill went differently,
use [Try a restore](https://github.com/fjvbn2003/duet-lab/issues/new?template=tryout.yml)
to identify the first step that differed in the public example.

## Start with a small reproduction

1. Check the [issues](https://github.com/fjvbn2003/duet-lab/issues) for related work.
   Include the command, versions, expected behavior and the smallest
   synthetic fixture that demonstrates the problem.
2. Fork the project and create a short-lived branch from current `main`.
3. Run the offline checks below, add a failing regression and run them again
   after the fix. Exercise the changed behavior on a disposable host.
4. Open a focused pull request against `main`. Describe the risk to existing
   data, test output, compatibility and how an operator can roll back.
   Drafts are welcome for early feedback.

### Offline

```sh
python3 -m unittest discover -s tests -v
./duet-lab replay --report sample.html
python3 examples/acknowledgements.py
```

### Small live test

Use a clean test account and a separate host. Integration scripts can
create and remove containers, networks, volumes or local fixtures with
reserved names. Keep production credentials and data off this host.

```sh
./duet-lab run valkey --json trial.json --report trial.html
./duet-lab restore valkey --json checkpoints.json --report restore.html
```

## Safety and review

Keep exactly two service endpoints. A third host may observe a test.
A failed probe must never promote, replace, redirect or delete a writer.
Show both refused and successful operations when changing recovery behavior.
Cover a retry after interruption and preserve both originals on uncertainty.
Redact identifiers, secrets, local paths and private network details from
public output. Use [private reporting](SECURITY.md) for vulnerabilities.

Review the engine-specific examples in [tests](tests/) and read
[the validation guide](docs/validation.md) before changing the experiment.
Use synthetic JSON. Never change a recorded measurement by hand. When
changing the pins, rerun all six trials, review the new recording, and run
`./duet-lab replay --report docs/index.html --replace`. A unit test compares
the published replay and pinned inputs to the recording. Keep English and
Korean strings together in the template. Check mobile widths, keyboard
navigation, reduced motion, replay controls and the JSON download.

### Change an interactive example

Edit the templates in `duet_lab/`. Generate the files served on GitHub
Pages and include them in the same commit. The tests check that the
recordings, pins and generated pages agree.

```sh
python3 -m duet_lab.catalog --build
python3 -m duet_lab.incident
python3 -m duet_lab.tabletop --build
python3 -m duet_lab.controls
python3 -m duet_lab.comparison --build
./duet-lab replay --report docs/index.html --replace
./duet-lab replay examples/restores.json --report docs/recovery.html --replace
python3 -m unittest discover -s tests
```

Try the English and Korean pages on a narrow screen and with just the
keyboard. For new measurements, include the source ID, expected failure
and a [reproducible drill](docs/validation.md#field-guide) with synthetic data.

### Check a restore

[Run a restore drill](docs/restore.md). Test both a valid earlier backup that
omits later acknowledgements and a complete later backup. Start the restore
only after cleanup of the pair. For changes to engine pins or the recorded
experiment, regenerate both `examples/restores.json` on macOS and
`examples/restores.linux.json` on Linux using `./duet-lab restore all`
with `--json` and a new file path. Review the results before updating the
fixtures. Never edit observed values by hand.

### Contribute an operator exercise

Pick an engine in [the handover exercise](docs/manual.md). Try each answer
in each of the four decisions. Unsafe options must keep the current step
open. Check that switching language preserves the decision and you can
reach the results with the keyboard. Ground each explanation in the
[recorded observations](examples/handovers.json) and add a [negative
test](tests/test_tabletop.py) for any new evidence requirement.

Generate partition results with `./duet-lab run all --json new.json` on
both macOS and Linux and review `examples/results.json` and
`examples/results.linux.json`. When a source pin changes, follow the
[operator evidence checks](docs/validation.md#operator-exercise).

### Add a comparison

Change both languages in [alternatives.json](duet_lab/alternatives.json).
Link upstream documentation. If you ran a matched experiment, identify the
exact competing behavior, use the same inputs and record the versions.
For a Duet-only trial, keep the other tool's claims separate from observed
results. Include the cost and an example of when to prefer the alternative.
[Reproduce the controls](docs/compare.md#repeat-the-git-and-sqlite-controls)
before changing a matched claim. For each of the two requirements, add one
specific first step that an operator can test. Regenerate the guide and
run the browser checks. Run `python3 -m duet_lab.comparison --verify`
to check the reviewed files against their pinned commits. This downloads
the evidence files from GitHub without executing them.

For the [SQLite history test](docs/sqlite.md), keep the order of commits
and evidence of each restored file. On trusted Linux x86-64 CI,
`tests/sqlite-history.sh` checks the archive digest before extracting a
temporary Litestream binary. The offline tests use only recorded results.

For the [filer interruption study](docs/seaweed.md), run
`./duet-lab compare-seaweedfs --json fresh.json` on a dedicated local Docker
host. Keep separate macOS and Linux observations, record differing results
and check both direct reads and the aggregate report. Never change a
recording to match an expected loss count. The live command also runs on
main and in full private CI. Pull requests test the saved evidence offline.

For [operator signatures](docs/signed-window.md), test a revoked key, a
changed input and a policy change during collection. Use disposable keys
and synthetic receipts. Never submit a key or a real recovery record.

For the [receipt audit](monitoring/window.md), run
`python3 examples/acknowledgements.py --signed --uncertain` and
`(cd monitoring && promtool test rules rules.test.yml)`. Test both nodes
missing the same confirmation, a signed attempt left out, and an expired
review. Keep operation IDs out of labels, command output and alert text.

For a [missing gauge](docs/metric-gap.md), keep `up` and the timestamp intact.
Drop `duet_healthy` on A and keep B healthy. When A starts missing
`duet_collector_success` instead, the alert timer should keep running.
Check pending, firing and recovery with
`(cd monitoring && promtool test rules rules.test.yml)`. Keep the recorded
synthetic run in `metric-gap.json` separate from new measurements.

For the [two role readings](monitoring/roles.md), test repeated responses, swapped
targets and missing flags separately. The Valkey stop is in `examples/role-flags.json`.
The six observations for etcd and ClickHouse are in `examples/voting-roles.json`.
Keep the observations intact and add new cases to `monitoring/rules.test.yml`.
When changing the rules, archive the previous files alongside their checksums so reviewers can still verify what ran.

For [alert delivery](monitoring/notice.md), keep the simulated inputs in `examples/role-notices.json`
separate from the two-VM trial in `examples/notice-valkey.json`. Use a local receiver.
Record receipt times as well as alert transitions. Check which alert resolved, then confirm
the same Review stayed open. Do not include webhook URLs or host credentials.

For the [reservation example](docs/reservations.md), keep both IDs and the
quantity in every observation. Check each stock count inside the transaction
and again after it closes. Run `python3 -m duet_lab.order_page` to recheck
the offline demo. Rebuild with `--build` only after reviewing all three
recordings. The live command requires a fresh Docker pair.

For [MariaDB and Valkey confirmations](docs/confirmations.md), run
`python3 -m duet_lab.confirmations`. Preserve the same client session
for each insert and its GTID, and for SET and both waits. Keep the
first healthy sample separate from the later key read. They can differ.

For the [JetStream exercise](docs/mirrors.md), check all three recordings
with `python3 -m duet_lab.nats_control`. Delete one message that had arrived
and another published while B was down. Verify each payload and the retained
count even if the lag and last sequence match.

### Rebuild a client bundle

Keep a new measurement with the code that produced it. Use
`test/results/ubuntu/` for a replication pair or `tests/ubuntu/` for
a transfer. Keep earlier trials and `examples/rc2/` intact. The current
selection lives in `clients.lock.json` and `examples/client-trials.json`.
When changing the PostgreSQL probe, repeat the
[order exercise](examples/approved_route/README.md) on both majors
and check the observations from both guests.

After an approved source change, review the [archive format](docs/bundle.md),
the lockfile, the field trial and each file digest. Build once from local
checkouts and once with `--fetch`. Compare the two files byte for byte.
Verify the full set and the affected subset. Reject altered archives and keep
`sql/pgduet.sql` and `lib/serve.py` from the same pgduet commit. Update `examples/duet-tools.sha256` only
after reviewing the difference. Keep the archive out of Git. Run
`python3 tests/verify_bundle.py --checkouts /reviewed` to check the digest
and run each reviewed command with `--version` and `--help`. The smoke test
also runs `pgduet serve` on an occupied loopback port. It must report the
bind failure before making a database query. The same test runs the
[Git and SQLite exercise](docs/copies.md) against the unpacked bytes. Keep
a regression where both copies pass and the later receipts fail. For a
network change, verify B with A off and repeat with the signer revoked
and with the service CA withheld. Regenerate the field guide with
`python3 -m duet_lab.catalog --build` after reviewing the observations. Only trusted
main builds publish a short-lived artifact after the other CI jobs pass.

For [installation and rollback](docs/deployment.md), run `tests/test_deploy.py`,
`tests/test_first_run.py` and `tests/verify_bundle.py`. Staging and preview
must leave the selection unchanged. Test a bad digest and a stale expected
selection. Keep first use of SQLite offline without extra programs.
For signed reports, install OpenSSH with `ssh-keygen -Y`. See `tests/test_deploy_signed.py`
for the swapped and revoked key cases. The bundle check runs the
[handover exercise](examples/signed_rollout.py) with disposable keys. The four comparisons
must return `1, 0, 2, 2` for B only, both hosts, an old request and a copy of A’s file.
See [release reproduction](docs/release.md).

### Check the client records behind `identify`

[Compare the three pgduet folders](docs/identify.md) and try the same change on a temporary copy.
Keep both matches for a file shared by RC1 and RC2. An extra probe must prevent an RC2 match.

```sh
python3 -B -m unittest discover -s tests -p 'test_identify*.py'
python3 -B tests/verify_client_checks.py --checkouts ../trial
```

The second command expects `../trial/TOOL/bin/TOOL` and the PostgreSQL side files.
Use the commits in the [dated index](examples/client-checks/2027-01-01/index.json).
For a network check replace `--checkouts ../trial` with `--fetch`. Only the 14 source files
come from GitHub. The verifier reads 25 local reports and recomputes the summaries
without running a client. The reports include additional single-host controls.

When adding a trial, keep its raw reports under a separate date. Review their contents for
sensitive information. Verify each source and report hash, the index digest in
`duet_lab/identify.py` and the [rebuilt illustrations](handbook/README.md).
A new trial alone must never change `clients.lock.json`.

### Test missing client responses

Use `python3 -m duet_lab.attempts` for the [offline replay](docs/attempts.md).
Test the receipt and attempt ledgers separately, then test their signatures,
conflicting IDs and a substituted file after the final row. For a new run
on an isolated Docker machine, use `--record fresh.json`. Check the actual
database response and both reads. Never turn uncertain attempts into successes
or retry the second write to produce a desired outcome.

### Browser checks

For changes to any of the interactive pages, use Node.js 20 or later and Chrome.
Set `CHROME_BIN` to the executable path for a nonstandard installation.
The npm packages are test dependencies only. Keep the generated pages
self-contained. The browser tests disable network access and check the
keyboard flow, translations, narrow layouts and automated accessibility
rules. Also verify the experience manually with a keyboard and screen reader.

```sh
npm --prefix tests/browser ci --ignore-scripts --no-fund --no-audit
npm --prefix tests/browser test
```
