# Duet Lab · Both orders are here. Can we restore?

[36-second film](backup.en.mp4) · [Captions](backup.en.vtt) · [Choose a stop](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#SQLite-stop) · [Reproduce](https://github.com/fjvbn2003/duet-lab/blob/209c9f39fb8e0f1e63c8227702b4551885da6557/examples/sqlite_stop.py) · [Observations](https://github.com/fjvbn2003/duet-lab/blob/209c9f39fb8e0f1e63c8227702b4551885da6557/examples/sqlite-stop.json)

Each stop is a separate trial. We used `sqliteduet` from RC2 to copy a temporary database with orders 42 and 43. We sent `SIGTERM` or `SIGHUP` to a `snapshot` or `receive` child on one computer. These trials cover neither power loss nor disk failure. Times below refer to the video.

## 00:00 · Both orders are here. Can we restore?

The transfer stopped. We can read orders 42 and 43 on B.

**We stopped one process at a time.**

## 00:06 · We stopped just before B.db appeared

There’s no B.db yet. Both orders are in the working directory.

**The working directory was hidden.**

## 00:12 · Now the database opens

The receipt is missing. Restore refused the copy and wrote no file.

**`.sqliteduet-*/image` and `B.db` point to the same file.**

## 00:19 · This time the receipt was saved

The checks passed. We restored both orders to a new file.

**We used the original key and request ID.**

## 00:27 · Missing receipt? Request a fresh copy.

Don’t make a receipt. Check the source and use a new request ID and path.

**Protect the working directory along with the backup.**

## Even when both files are present

Verify the receipt with the original key and request ID. Compare against the separately approved hash. Restore to a fresh path and check each order against the application’s acknowledgements.
