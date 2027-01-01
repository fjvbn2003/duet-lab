[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)

## Restore two orders

**Set aside ten minutes for the exercise**, plus setup and download time. Stop if asked for a real database path or credentials.

**An intact backup can omit the last order.** The [browser exercise](https://fjvbn2003.github.io/duet-lab/recovery.html) compares two recorded restores. You can restore both orders on a laptop. The commands use a temporary SQLite database and require no server.

### Set up

Use Linux or macOS with Python 3.9+ linked to SQLite 3.31+. Start in a fresh directory. You need no production access, administrator rights, Docker or pip.

**Using s3duet from RC1 or RC2?** Object data can match even when metadata such as a store number is missing. [Check the original record before recovery](https://github.com/fjvbn2003/s3duet/wiki/Saved-checkpoints).

[Get the offline kit](https://fjvbn2003.github.io/duet-lab/download.html?lang=en). Choose [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.2/Duet-offline.zip) from the [v0.1.0-rc.2 prerelease](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2). Compare its size and SHA-256 locally in your browser. [Verify the build source](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.md) separately before extracting into an empty directory. GitHub’s automatic source archives omit the other twelve clients.

Open `Duet/START.en.html` for the recordings. For a real restore, open a terminal **in the extracted `Duet` folder**. If you have RC1, follow its [own instructions](https://github.com/fjvbn2003/duet-lab/blob/v0.1.0-rc.1/docs/deployment.md).

```sh
python3 -B duet-lab/duet-lab doctor --evidence . &&
python3 -B duet-lab/duet-lab demo
```

Look for `Matched archived two-guest trial` and `Local checks passed`. This compares the selected client to a past trial. If a check fails, stop. Verify the ZIP again and start with a fresh folder.

### From a Git checkout

On a connected machine, clone the lab. It fetches a tested SQLite client and checks its hash before running it.

```sh
git clone https://github.com/fjvbn2003/duet-lab.git
cd duet-lab
python3 -B duet-lab demo --fetch
```

### Read the result

Expect these five lines from `demo`. **The rejection in step 3 is expected.**

> `1. Backed up order 42, then accepted order 43.`
>
> `2. The backup passed its check. Only order 42 came back. Order 43 was missing.`
>
> `3. The first backup was rejected for the second request.`
>
> `4. A new backup restored both orders, 42 and 43.`
>
> `Temporary databases and key removed. No service contacted.`

The backup check tells you whether the file is readable. To tell whether order 43 is present, compare restored rows with the list of accepted orders.

The lab removes temporary keys and databases on normal exit. This single-host exercise leaves [transfer and freshness checks](https://github.com/fjvbn2003/duet-lab/blob/main/docs/standby.md) for your own pair.

**If your output differs**, inspect the actual interpreter with `python3 -c "import sqlite3, sys; print(sys.version, sqlite3.sqlite_version)"`. On a disconnected machine follow the [offline guide](https://github.com/fjvbn2003/duet-lab/blob/main/docs/release.md). Stop on a checksum mismatch and recheck the reviewed source.

---

[12 illustrated recovery cases](https://github.com/fjvbn2003/duet-lab/wiki/Visual-drills)
