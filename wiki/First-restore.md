[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/First-restore-KO)

## Restore two orders

**Set aside ten minutes for the exercise**, plus setup and download time. Stop if asked for a real database path or credentials.

**An intact backup can omit the last order.** The [browser exercise](https://fjvbn2003.github.io/duet-lab/recovery.html) compares two recorded restores. The commands here create a real temporary SQLite database on your computer.

### Set up

Use Linux or macOS with Python 3.9+ linked to SQLite 3.31+. Start in a fresh directory. You need no production access, administrator rights, Docker or pip.

Get [Duet-offline.zip](https://github.com/fjvbn2003/duet-lab/releases/download/v0.1.0-rc.1/Duet-offline.zip) from [v0.1.0-rc.1](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.1). [Check provenance and SHA-256](https://github.com/fjvbn2003/duet-lab/blob/cdf1a56dbfc2272e77f3027e79156b3836201cdf/docs/release.md) before extracting into an empty directory. Keep the reviewed commit and digests independently. GitHub's generated source archive omits the other tools.

Open `Duet/START.en.html` for six browser exercises. To perform a real restore, run both commands from `Duet`.

```sh
python3 -B duet-lab/duet-lab doctor
python3 -B duet-lab/duet-lab demo
```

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

[Choose one of 12 tools](https://github.com/fjvbn2003/duet-lab/wiki/Choose-a-tool)
