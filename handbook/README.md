# Improve the Duet Wiki

[한국어](README.ko.md) · [Read online](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en) · [GitHub Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

To read offline, open the guide and choose **Save offline** near the title or **Save this guide** at the bottom. Open the saved HTML file. Try both backups, change the language, search and print without a server. Links marked ↗ require a connection. The single file contains the instructions and example. Download and verify the [prerelease](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) separately to run the tools.

**Sharing a PDF?** Turn off **Headers and footers** in the print dialog.
Otherwise your browser can print the path to your local folder.
In Chrome, PDFs saved from the current `main` guide link to the public drills.
Keep the original `docs` folder together to run them offline.
If you printed from RC2, check the links before sharing or print again from the
[latest guide](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en).

Search for `gitduet` and open the first result. The [branch deletion case](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#gitduet) explains what each copy kept, when to stop and which alternative fits. The 12 cases, central chapters and example are available in both languages.

If you don’t know the tool name, try a symptom or error code such as `missing order`, `switch writes` or `ClickHouse 319`. Words can appear in any order. Enter opens the first result. Escape clears the search. Type flags, metric names and versions as shown in the guide. Search runs in your browser.

For a longer question, include the engine and the symptom. Try `SQLite backup passed integrity_check`. Open the SQLite case to see the two lists of order IDs. A **related** result matches only part of your question. Read the excerpt and confirm the engine, version and stop condition before using any example.

**Which download?** The [RC2 ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=en) includes the searchable guide and six exercises. Extract the full folder, keep `duet-lab/docs/` together and open `START.en.html`. Save the guide separately for RC1. Browser exercises use recordings and examples and never contact your services.

[Will order 43 come back?](https://fjvbn2003.github.io/duet-lab/backup.html?lang=en) was added after RC2. Choose **Save a copy** on the site to keep the drawings, films and captions in both languages in `Duet-43.html`. In a new kit from `main`, open `START.en.html` and look under **Restore two orders without a server**.

[Shift notes](https://fjvbn2003.github.io/duet-lab/shift.html?lang=en) was added after RC2. Choose **Save this workbook** to keep a single HTML file. In a kit built from `main`, open `START.en.html` and choose **Shift notes and printable answers**.

The diagrams use the [installation trial](../examples/upgrade-rc2.json), [proxy trial](../examples/approved_route/observed.json), [file transfer with hostnames](../examples/weedduet/partition-rejoin.json) and [receipt example](../examples/acknowledgements.py). When editing the [two translations](shift/scenes.py), check the [inputs to the diagrams](shift/evidence.py). If a measurement changes, keep the original record and review the explanation.

## Check which files B could read

[Compare two interruptions](https://fjvbn2003.github.io/duet-lab/scans.html?lang=en) was added after RC2. Choose **Save offline** or open **Twelve files sent from A** from `START.en.html` in a new kit. **Print** separates the questions from the answers.

The [recording](../examples/seaweed-operations.json) contains 20 trials. Check the two reads separately. In the early kill on the Rocky Linux pair, B read two files after the sync pause and twelve after the network cut. The 100-file exercise runs in the other direction. If a new run differs, keep this recording and add the new observations separately. Review both languages and the answer sheet before changing the example in [handbook/scans](scans).

After rebuilding, run `node --test tests/browser/scans.test.cjs`. It checks each file ID and repeats the exercise offline with the keyboard.

## Correct a page in a pull request

1. Create a short branch from the current `main` in your [fork](../BRANCHING.md). No access to the Wiki repository is required.
2. Edit the [Markdown](../wiki/) in both languages. Keep the corresponding `-KO` page and English page together. For new pages, link both editions from `Home.md` and `_Sidebar.md` and check the previous and next links. Top-level pages use the first two lines for navigation and spacing, a `##` title, `###` sections and a footer below a horizontal rule.
3. Write fenced examples using `sh` or `text`. Keep shell commands aligned across languages apart from the language flag. Use full HTTPS links. Never paste a credential, a real host name or production output.
4. Regenerate `docs/guide.html` and include it with the Markdown in one PR. Test the browser example and any changed commands with synthetic inputs on a disposable system. Explain what someone should see when the exercise **fails**.

For a tool's Wiki, edit [`handbook/projects/<tool>.md`](projects/) instead of adding a central chapter. Start from the [Git case](projects/gitduet.md). Use a `##` heading that names the symptom or result. Include one reproducible observation, a reason to stop, an alternative and links to the evidence. Put English before Korean, separated by a horizontal rule. Check that each edition opens the matching tool, language and pilot exercise. Put commands in the linked, tested instructions.

The standard checks need Python 3.9 or later and no installation. To rebuild, use a fresh disposable environment with Python 3.12 and internet access. Run from the repository root in a POSIX shell.

```sh
envdir="$(mktemp -d)"
python3.12 -m venv "$envdir/guide"
py="$envdir/guide/bin/python"
"$py" -I -m pip install --require-hashes --only-binary=:all: --no-deps -r handbook/requirements.txt
"$py" -B -m handbook.build --write
"$py" -B -m handbook.build
python3 -B -m handbook.sources
python3 -B -m unittest discover -s tests -p test_wiki.py
python3 -B -m unittest discover -s tests -p test_project_guides.py
git diff --check
```

Review the diff. The temporary directory contains the environment and can be discarded. The source check verifies navigation, shell examples, linked chapters, the Wiki digest and embedded assets. CI also rebuilds the HTML from scratch and exercises it [offline in Chrome](../tests/browser/pages.test.cjs). These checks cannot detect a misleading explanation or prove a real restore.

If a chapter is hard to find, try a reader’s question in both languages. Add alternative questions to `questions` in [the guide script](handbook.js) only when the chapter answers them. They can appear in results. In the [browser test](../tests/browser/pages.test.cjs), phrase the question differently and check which article Enter opens. Read it to confirm that it answers the question. Use fictional addresses, accounts and orders.

## Find a page that depends on a second file

Opening an HTML file directly can hide a problem. Firefox may ask a web server for a tab icon
at the site root and report a blocked request. Each page carries its own copy of the mark.
The generator hashes each script and stylesheet before inserting the report data.
After changing either one, rebuild the page from its source.

The first test checks the hashes and icon in each page. The second opens every page on a
temporary loopback server and fails on extra requests or console errors. It uses Node.js 20+
and Chrome. Install the browser dependencies as described in the drills below.

```sh
python3 -B -m unittest discover -s tests -p test_page_icon.py
node --test tests/browser/site.test.cjs
```

## Check the key after the last reply

[Trial 2](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en) ends at 168 in the client log. **Check B** only counts keys 1 through 168.
**Both nodes** looks for 169 and finds one copy on each server. Keep the counts separate so the page never implies two requests.

- Copy [the observations](reply.json) byte for byte from `test/results/ubuntu/client-reply.json` at the `mariaduet` revision in `clients.lock.json`.
  If a trial changes, check the [captions in both languages](reply.py), Wiki, README and images against it. The log cannot tell us exactly where the request stopped.
- Run `python -m handbook.build --write` and then `node tests/browser/reply-preview.cjs` to rebuild both images.
  `node --test tests/browser/reply.test.cjs` checks the query range, saved bookmarks, narrow screens and print layout.
- Print [trial 3 during the B check](https://fjvbn2003.github.io/duet-lab/reply.html?lang=en&trial=3&step=2). Every step should print all three lookups on one sheet.
  The times are single observations in one VM. They cannot give us a recovery deadline.

## Check the row that appears with the receipts

Open the [ledger](https://fjvbn2003.github.io/duet-lab/receipts.html?lang=en) and find two differences. Select **Add the receipts**. The row for `r-003` should appear. Copy the URL to another tab and check that it still shows that row.

The [example](../examples/acknowledgements.py) supplies the three sets of records in `incident()`. The [page builder](receipts.py) runs the comparison. If the table looks wrong, run the CLI first. Find `r-003` with two `missing` cells and `equal` in the last column.

Edit the [builder](receipts.py) for changes to either translation or the [print diagram](../docs/receipts.en.svg). Use the virtual environment and browser dependencies described above.

```sh
python3 -B examples/acknowledgements.py
python3 -B -m handbook.build --write
python3 -B -m unittest discover -s tests -p test_receipts.py
node --test tests/browser/receipts.test.cjs
```

## Update the handoff between orders 2 and 3

At [step four](https://fjvbn2003.github.io/duet-lab/route.html?lang=en&step=4) A accepts a direct write from the app. The proxy closes the connection. Keep both observations visible. B acknowledges order 3, and A's copy stays unconfirmed until the final read.

- Edit both captions and the drawings in [route.py](route.py), the controls in [route.js](route.js) and the screen and print styles in [route.css](route.css). Regenerate `docs/route.html` with the build commands above.
- After changing the [exercise](../examples/approved_route/README.md), run both versions in isolation. Compare both `--report` files with the [recorded observations](../examples/approved_route/observed.json). Explain each change in the PR. Updating hashes alone leaves the results unverified.
- When the picture changes, install the browser test dependencies and run `node tests/browser/route-preview.cjs` to refresh both previews. Check links in the saved HTML file and the extracted guide separately. Print on A4 and check steps 1–4 on the front and 5–8 on the back.

The [late commit](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#drain-en) uses a fresh pair. [Run both versions](../examples/approved_route/README.md#commit-after-revoking-access)
and compare with [the observations](../examples/approved_route/drain.json) using `handbook.drain`.
Use orders seen from another connection in the drawing. The original transaction can already see its own insert.

The [prepared order](https://fjvbn2003.github.io/duet-lab/route.html?lang=en#prepared-en) compares separate trials.
[Repeat both outcomes on each version](../examples/approved_route/README.md#a-transaction-with-no-app-session)
and compare the [recording](../examples/approved_route/prepared.json) using `handbook.prepared`.
After editing the [figure](prepared.py) or [motion](prepared.css), visit all three views using the keyboard.
The differing order IDs must be clear with motion turned off.
Open a selected outcome in a fresh tab and switch languages. You should see the same order IDs.
**Print all three readings** puts the initial state, commit and rollback on one sheet.
The browser’s usual print command still prints the eight scenes on two pages.

```sh
python3 -B -m unittest discover -s tests -p 'test_*route.py'
python3 -B -m unittest discover -s tests -p 'test_drain*.py'
python3 -B -m unittest discover -s tests -p 'test_prepared*.py'
npm --prefix tests/browser test
```

PRs check the recording and the browser. On `main` we also simulate both directions for all five profiles with HAProxy, then run a real PostgreSQL pair on 16.16 and again on 19.0. A mismatch stops the offline bundle build.

## Read order 2 in both ledgers

Open [the MariaDB trial](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en), choose **Committed** and
follow the link to PostgreSQL. Choose **Rolled back**, then return to MariaDB.
Both ledgers should show order 1 alone. Before the decision, the two MariaDB servers each
reported one prepared transaction. Only A reported it in our PostgreSQL setup.

Choose **Play** on [the first scene](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en&scene=1).
The upper clock shows when we read the servers. The lower one tracks playback.
The second trial starts from scratch at 17 seconds. [Compare the lists at 28 seconds](https://fjvbn2003.github.io/duet-lab/xa.html?lang=en&scene=6).
Seeking or switching languages pauses playback. Close the film and check that your original reading is still selected.

- When editing the [six scenes](xa_film.py), check the [landscape layout](xa_film.css).
  The recording supplies both the times and the tables. Keep each host’s count separate.
  The commit used a new transaction in a separate trial.
- Edit both translations in [xa.py](xa.py). Keep the [recording](xa.json) byte-for-byte identical
  to the pinned MariaDB `test/results/ubuntu/prepared-xa.json`. Leave out transaction IDs.
- When the tables change, regenerate both previews in the order below. Use the Wiki build
  environment for the first command and install the browser dependencies as above.
- Open a file from **Save this page** and then `START.en.html` from the installation ZIP.
  The saved file links to the public site for the other exercise. The ZIP lets you switch
  between exercises without an Internet connection.

```sh
python3 -B -m handbook.build --write
node tests/browser/xa-preview.cjs
python3 -B -m unittest discover -s tests -p 'test_xa*.py'
node --test tests/browser/xa.test.cjs tests/browser/route.test.cjs
```

## Update a four-step recovery drill

Start with [order 43](https://fjvbn2003.github.io/duet-lab/flow.html?tool=sqliteduet&lang=en&step=1). Select **Play**, then compare both copies when playback stops. Read the [handoff exercise](../wiki/Visual-drills.md) for the teaching goal. The current site and new local builds include the diagrams. The existing RC2 archive has its original guide.

1. Read the pinned experiment in [the project chapter](projects/). Check that the labels refer to the same event, unit, and pair of copies. A node count, a client receipt count and a revision are different measurements. Mark separate controls and abbreviated digests in the text.
2. Edit both languages in [flows.json](flows.json). The first two strings in each language label A and B. The next four are the question, two options and the explanation. `correct` indexes the options from zero. Each `frames` item has the two displayed values, the state and three strings per language for the heading, explanation and diagram label. The third step is the decision. Step four can still be a refusal.
3. Check [the evidence mapping](flow.py) against the original records before changing a value or direction. List any illustrative intermediate states in the review. Preserve the transfer direction, the stop condition and the distinction between an offline example and a deployment. Rebuild with the commands above.
4. Run the checks below with Python, Node.js 20+ and Chrome. Open the file with networking disabled, try the other language at step three and print both editions. Check that every A4 page has a single diagram, four observations and a decision. Turn motion reduction on and use the arrow keys. A disabled script must leave the transcript readable.

```sh
python3 -B -m unittest discover -s tests -p test_flow.py
python3 -B -m unittest discover -s tests -p test_project_art.py
npm --prefix tests/browser ci --ignore-scripts --no-audit --no-fund
npm --prefix tests/browser test
```

The build produces [the standalone drill](../docs/flow.html), embeds the same drawings in the searchable guide and writes [two SVG files per tool](../docs/diagrams/). Keep generated files in the same PR as their sources. Changes to a diagram can ship in separate client PRs. Copy `<tool>.svg` and `<tool>.ko.svg` to `docs/recovery.svg` and `docs/recovery.ko.svg` in the corresponding project. Preserve descriptive alternative text and a regular link to step one. With all twelve checkouts under `../projects/`, the following command compares files and links without editing or publishing anything.

```sh
python3 -B -m handbook.project_art ../projects
```

### Follow focus across a set of choices

Tab into a group in both languages, then use the right and left arrows. Watch for two changes. The selected answer should change, and a visible outline should follow the focused option. In WebKit, a radio reached by an arrow key can have focus without matching `:focus-visible`. Where the native control is visually hidden, style its visible neighbour with `input:focus`.

The default suite uses Chrome. If you have the matching Playwright browsers installed, run the same checks from the repository root with either engine.

```sh
DUET_FOCUS_BROWSER=webkit node --test tests/browser/radio.test.cjs
DUET_FOCUS_BROWSER=firefox node --test tests/browser/radio.test.cjs
```

### Editing the SQLite interruption example

The [drawing](../docs/interrupted.en.svg) and [video transcript](../docs/clips/backup.en.md) use the same [observations](../examples/sqlite-stop.json). Repeat the [experiment](../wiki/SQLite-transfer.md) first. Identify the client by its file digest. The two tested builds display the same version.

1. Stop a separate run at each boundary with the same signal. The orders should match at the last two stops, but only the last copy should restore. Investigate any discrepancy before editing the illustration.
2. Update [the drawing](interrupted.py) and rebuild both languages. Keep the distinction between `copy.db` in the exercise and `B.db` in the experiment. Try the keyboard controls. Print from each stop and check that all three results appear.
3. For video changes, review the MP4, WebVTT and Markdown files under `docs/clips/backup.{ko,en}` together. Look for `receipt_invalid` at 00:12, a successful restore at 00:19 and the comparison at 00:27. The single saved guide does not include the video files.
4. Update [file digests](interrupted.json) after review. Run `python3 -B -m unittest discover -s tests -p test_sqlite_stop.py` to check the drawings, cue times, captions and digests.

### Which file did `reconcile` read?

The [two-receipt worksheet](https://fjvbn2003.github.io/duet-lab/order-43.html?lang=en)
compares a restored copy with the closing export. Keep the [four recorded outcomes](../examples/order-43.json)
in argument order. Run `python3 -B examples/order_43.py` from the Lab root to check
the current behavior against two fresh SQLite restores. The RC columns are historical.
After editing [the template](order_43.py), style or script, rebuild the guide and run
`python3 -B -m unittest discover -s tests -p test_order_43.py`. Tab to **Swap order**.
In the earlier version the exit code should change. In `0dbd058` the two files stay
unread. Check that the four rows and the blank shift record fit on one sheet.
Run `node tests/browser/order-preview.cjs` to refresh [the link preview](../docs/order-43.png)
after changing the heading or the receipts. Only the restored copy should lack order 43.

### Editing the order 43 exercise

Copy 01 on [the worksheet](../docs/backup.html) comes from the first [restore between two VMs](../examples/upgrade-rc2.json). Copies 02 and 03 come from the last two [interruption trials](../examples/sqlite-stop.json). They are separate runs. Adding a receipt to 02 would change the experiment.

1. Edit the wording or drawings under [backup](backup/). `compare()` reads the order numbers and answers from the records. If the video or captions change, review the digests above.
2. Run `python3 -B -m handbook.build --write` and `python3 -B -m unittest discover -s tests -p test_backup.py`.
3. Move just `docs/backup.html` into an empty directory. Disconnect and open it. Pick both orders on 02. Check the explanation for the refusal. Pause at 15 seconds and switch languages. Skip to 22 seconds and look for the receipt.
4. Run `node tests/browser/backup-preview.cjs` after editing the drawings or title. Review [the link preview](../docs/backup.png).
5. Preview a printout in each language. Page one has three questions with space to write. Page two has the answers and sources. With scripts disabled, both languages print in sequence.

All three files print `sqliteduet 0.2.0`. `examples/sqlite_stop.py` accepts only reviewed file digests. In `sqlite-stop.json` each client points to its observations through `clients[].result`. The RC2 film and the lab kit use `stops`. The [cleanup change](https://github.com/fjvbn2003/sqliteduet/commit/775bdcea53c5308727eef1804fd60824f0504bb0) uses `cleaned`.

For each build, two commands, two signals and three stopping points give 12 runs per environment. Compare orders, receipts and exit codes across all five environments. Only the working copy and the link between the names changed. If a restore changes too, review the explanation and the answers together.

Try **Check my sqliteduet file** with a renamed copy. A different file of the same size must never match. Keep the filename and contents out of storage. Readers without browser hashing should still have the commands and list of digests.

### Export a short animation

A reader can open a GIF on demand. It plays once and stops. Use a linked SVG in each tool Wiki and README so the default view stays still. The Wiki uses the project’s exact image and first-step URL. The downloadable guide embeds the SVG.

When the story changes, use [the renderer](../tests/browser/story.cjs) with the same browser setup and FFmpeg available on the command line. The script opens the local page with networking disabled. It writes clips, the share preview and a manifest to a new directory. Try this from the repository root.

```sh
scratch="$(mktemp -d)"
node tests/browser/story.cjs "$scratch/review"
```

Inspect every changed clip in both languages. Check where it stops and read every label. Copy the reviewed GIFs and preview from the new directory to `docs/animations/` and the corresponding manifest entries to `handbook/animations.json`. Rendering on a different machine can change fonts and pixel hashes. Keep the unchanged clips and their hashes. Run `python3 -B -m unittest discover -s tests -p test_animation.py`. The test checks the scene fingerprint and exported bytes separately.

## Edit a case and its preview

The [case library](https://fjvbn2003.github.io/duet-lab/cases/) works with scripts disabled. For example, the [Git case](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html) follows a single deleted branch through two different copies. Share the URL of the edition your reader needs. For all cases in a single file, use **Save offline** in the guide.

- Edit the title, observation and stop condition in the [tool Wiki sources](projects/). Separate the heading, quick links, observation, **When to stop**, choice, evidence links and contribution links with blank lines. Begin the Korean stop paragraph with **중단할 때**. Pin the first evidence link to the full commit ID of the experiment.
- Take both [values for the figure](observations.json) from the same experiment. Identify the units and when the reads were made. Check both languages against the source. The SQLite figure uses orders 42 and 43 from the first restore exercise.
- Update the [alternative and trade-offs](../duet_lab/alternatives.json) together with the comparison guide. A reviewer should be able to reproduce the conditions, inspect the result on each node and tell which operations must stay blocked.

The second illustration uses [notes from the Ubuntu trials](fieldnotes.json). The two-order SQLite exercise and the live transfer of 1,505 rows are separate tests. Find the tool in [the client lock](../clients.lock.json) and match `report` and `report_sha256` to an entry under `reports`. When that file changes, verify both translations, the units, the order of operations and the values before updating the digest. Keep rows in the same order in both languages. Link the pinned fixture when a value such as the fourth NATS payload only appears in the test code.

SeaweedFS has two later records. The [one-VM run](../examples/weedduet/partition-rejoin.json) compares missing paths with lookup errors. The [two-VM run](../examples/weedduet/partition-pair.json) changes one byte in a separate offline copy. Both files come from the commit in `WEED_RESULTS` in the [illustration source](fieldnotes.py). Check each file against that revision before updating its digest. Keep the original failed run when a later trial passes.

The build above produces `docs/guide.html`, both editions under `docs/cases/` and `docs/sitemap.xml`. Run the case check after rebuilding. Editing a paragraph below the figure keeps its existing preview.

```sh
python3 -B -m unittest discover -s tests -p test_case_pages.py
python3 -B -m unittest discover -s tests -p test_ubuntu_cases.py
```

If the visible preview changes, including the title, result values or style, use Node.js 20+ and Chrome in a disposable checkout. Set `CHROME_BIN` to select a specific executable. Inspect the refreshed 1280×640 PNGs for missing Korean glyphs or clipped text.

```sh
npm --prefix tests/browser ci --ignore-scripts --no-fund --no-audit
node tests/browser/previews.cjs
python3 -B -m unittest discover -s tests -p test_case_pages.py
npm --prefix tests/browser test
```

Review `handbook/previews.json` and any changed sources, HTML, PNGs and sitemap together. Automated layout checks cannot establish that the numbers are correct or that the recovery policy fits an application.

### Updating the two inserts with the same key

[These timestamp pairs](clock_order.json) come from [two hosts accepting the same key](../docs/validation.md#pgduet-pair).
The [preload and payments checks](../examples/pgduet-pair.json) ran separately. Use disposable hosts for any experiment that writes to both nodes.

1. Use one monotonic client clock to time the gap between the first acknowledgment and the next request. Subtract A’s row timestamp from B’s separately. Record both in microseconds.
2. Read back the final values from both nodes independently. Never fill them in from the timestamps. Check each conflict log for the discarded value and resolution. Publish only synthetic values.
3. Compare the evidence with the source records before updating the fingerprint in the [renderer](clock_order.py). The fingerprint is the SHA-256 of compact JSON with sorted keys. Review the [regression tests](../tests/test_clock_order.py) and both translations.
4. Go offline and follow the operations guide to order 52. Use the arrow keys to select 53. The final and discarded values should trade places. Print with 53 selected. Both orders must appear together on one page.

### Reviewing receipt 43

1. Read the [test conditions](../docs/validation.md#receipt-inventory). Only the preloaded case appears in the diagram. Query the catalogs and `pgduet.managed` independently on both nodes. Distinguish an untracked table from an empty one.
2. Before updating the [record](receipt_inventory.json), repeat both setups in both version orders. Capture exit codes and the table named by each message. Compare heartbeat rows before and after the three commands. Use only synthetic data.
3. After comparing with the original records, update the SHA-256 of compact sorted JSON in the [renderer](receipt_inventory.py). Run the [regression tests](../tests/test_receipt_inventory.py). Choose each check with the keyboard. The receipt stays on B. All three outcomes should appear on paper.

### Follow the quota alarm before order 43

1. Match the client digest in the [recording](etcd_space.json) against the [RC2 list](../examples/rc2/clients.lock.json). Identical client bytes say nothing about the host, container or certificates.
2. Read the [test conditions](../docs/validation.md#etcd-space). Record which member raised the alarm, both revisions around the marker and the value read from each node for orders 43, 44 and 45.
3. If the recording changes, review the [renderer](etcd_space.py) and [regression tests](../tests/test_etcd_space.py). Keep both bars on one scale. Check that the learner’s file size is distinct from the bytes in use. With scripts off, open the case from the ZIP start page and step through it using the keyboard. Print all three states.

### Order 208 and the first approval

1. Try all four runs in [Valkey](../docs/cases/valkeyduet.html#replica-window). In `f8` only A’s copy has 208. Neither has 209. Run `w8` is separate. A `null` value for `acknowledged` means no `WAIT` was issued.
2. Choose the active bundle alone in [Git](../docs/cases/gitduet.html#saved-refs). The amount should read 900 with the old amount missing. The [exercise](../docs/validation.md#saved-refs) needs a different version from the kit.
3. Start with the [Valkey](../examples/valkey-receipts.json) and [Git](../examples/git-kept.json) records. When replacing them, compare with the original runs before reviewing the digests in the [generator](recovery_records.py), both languages and the [tests](../tests/test_recovery_records.py). Check that print preview and the screen agree.

### Invoice 43 and the empty closing file

1. Compare the [two-VM readings](../examples/s3-invoice.json) with the [client records](https://github.com/fjvbn2003/s3duet/tree/02c060f7da7d384bf144a4db4269a2fe81a48ff2/tests/ubuntu). Review the fingerprint in the [renderer](recovery_records.py) and the [tests](../tests/test_recovery_records.py) when replacing a recording.
2. [Replay the trial](../docs/validation.md#saved-invoice), then use arrow keys to read [all five scenes](../docs/cases/s3duet.html#saved-invoice) from the ZIP with scripts off. In rows 3 and 5 the live stores agree but B fails the audit. Check both printouts for five scenes and a final count of one object and 28 bytes.

## Check the recovery worksheet

The [worksheet](https://fjvbn2003.github.io/duet-lab/pilot.html?lang=en)
uses both tables in [Pilot](../wiki/Pilot.md) and [Pilot-KO](../wiki/Pilot-KO.md).
Keep every tool in both tables. Each row needs a test event and a concrete
reason to hold. Use plain text. Run `python -m handbook.build --write` in the
environment above and review `docs/pilot.html` with the updated guide.

Check the [recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_objective_defined_recovery.html) for the workload and
[rehearse the plan](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_planning_for_recovery_dr_tested.html) in isolation.
Keep lost requests, the recovery point gap and interruption time separate.
An earlier snapshot can miss orders even when the restore finishes quickly.

Try a missing order with a limit of zero. Exceed a time limit, clear it,
then leave isolation unknown. A fully checked form still requires operator
review. Check each language, the printed page and the Markdown download.
Keep test evidence private. The worksheet cannot verify operator entries.

```sh
python3 -B -m unittest discover -s tests -p test_pilot.py
npm --prefix tests/browser test
```

## What makes a useful change?

| Reader's question | What to include |
| --- | --- |
| Will this fit my system? | A supported example with a tested version, a case to avoid and the alternative to consider. |
| Can I try it safely? | Prerequisites, initial directory, privileges, network access, sample inputs, expected output, side effects and cleanup. |
| Can I stop here? | A failed or ambiguous result, what must stay blocked, which evidence to retain and how to retry. |
| Can we operate it? | A drill for data loss and downtime limits, an independent comparison, application checks and a rollback. |

For a usability check, ask someone unfamiliar with the tool to attempt the [pilot](../wiki/Pilot.md) with no coaching. Record setup time, first correct restore, any intervention, their interpretation of the old backup and their decision when isolation is uncertain. Keep private results local. An optional [short report](https://github.com/fjvbn2003/duet-lab/issues/new?template=tryout.yml) should use only public example data. A passing automation run and a human completing the task are separate observations.

### Examples we learned from

[Litestream](https://litestream.io/getting-started/) names prerequisites and restores to a different file. [restic](https://restic.readthedocs.io/en/stable/045_working_with_repos.html) shows what a repository check reads and how full data reads affect time and transfer cost. [PostgreSQL](https://www.postgresql.org/docs/18/warm-standby-failover.html) covers the former writer returning after a failover. [etcd](https://etcd.io/docs/v3.6/op-guide/recovery/) explains what clients with caches or watches need after a restore. These are references for writing and testing. Apply the recovery procedure for the exact engine and topology you run.

## Publishing after review

A maintainer publishes reviewed pages to the separate [GitHub Wiki repository](https://docs.github.com/en/communities/documenting-your-project-with-wikis/about-wikis). Pages serves the generated guide from `docs/`. Use a fresh Wiki clone and compare it with the last published source before copying changes. Reconcile direct Wiki edits in a PR first. Review the exact Markdown changes, including renames or removals, and run the comparison below from the Lab checkout with the updated Wiki clone alongside it.

```sh
python3 -B -m handbook.sources --compare ../duet-lab.wiki
```

To check all tool Wikis, use fresh clones of `https://github.com/fjvbn2003/<tool>.wiki.git` under `../project-wikis/<tool>/`. The following read-only check compares each `Home.md` to its reviewed file. It accepts a missing final newline from the web editor. If a page differs, review the two histories before publishing. Leave any other Wiki pages intact.

```sh
python3 -B -m handbook.sources --compare-projects ../project-wikis
```

Push a normal fast-forward update only after the comparison passes. Recheck the public pages, language switches, links and offline download as a signed-out visitor. Never give an untrusted PR credentials for publishing.

## Point readers at a new evaluation build

After downloading the published assets again and verifying their provenance, update the
tag, commit, size and ZIP digest in [download.json](download.json) and the
[release path checks](../tests/test_download.py). Run
`python3 -m handbook.download /path/to/Duet-offline.zip` against the actual ZIP.
Exercise both editions of the README, Wiki, installation and verification steps and rebuild
the guide. The browser reads a ZIP into memory only when its size matches a known release.
Review the local verification design if a ZIP grows beyond 32 MiB.
