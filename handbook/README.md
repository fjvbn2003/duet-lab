# Improve the Duet Wiki

[한국어](README.ko.md) · [Read online](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en) · [GitHub Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

To read offline, open the guide and choose **Save offline** near the title or **Save this guide** at the bottom. Open the saved HTML file. Try both backups, change the language, search and print without a server. Links marked ↗ require a connection. The single file contains the instructions and example. Download and verify the [prerelease](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) separately to run the tools.

Search for `gitduet` and open the first result. The [branch deletion case](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en#gitduet) explains what each copy kept, when to stop and which alternative fits. The 12 cases, central chapters and example are available in both languages.

If you don’t know the tool name, try a symptom or error code such as `missing order`, `switch writes` or `ClickHouse 319`. Words can appear in any order. Enter opens the first result. Escape clears the search. Type flags, metric names and versions as shown in the guide. Search runs in your browser.

For a longer question, include the engine and the symptom. Try `SQLite backup passed integrity_check`. Open the SQLite case to see the two lists of order IDs. A **related** result matches only part of your question. Read the excerpt and confirm the engine, version and stop condition before using any example.

**Which download?** The [RC2 ZIP](https://fjvbn2003.github.io/duet-lab/download.html?lang=en) includes the searchable guide and six exercises. Extract the full folder, keep `duet-lab/docs/` together and open `START.en.html`. Save the guide separately for RC1. Browser exercises use recordings and examples and never contact your services.

## Correct a page in a pull request

1. Create a short branch from the current `main` in your [fork](../BRANCHING.md). No access to the Wiki repository is required.
2. Edit the [Markdown](../wiki/) in both languages. Keep the corresponding `-KO` page and English page together. For new pages, link both editions from `Home.md` and `_Sidebar.md` and check the previous and next links. Top-level pages use the first two lines for navigation and spacing, a `##` title, `###` sections and a footer below a horizontal rule.
3. Write fenced examples using `sh` or `text`. Keep shell commands aligned across languages apart from the language flag. Use full HTTPS links. Never paste a credential, a real host name or production output.
4. Regenerate `docs/guide.html` and include it with the Markdown in one PR. Test the browser example and any changed commands with synthetic inputs on a disposable system. Explain what someone should see when the exercise **fails**.

For a tool's Wiki, edit [`handbook/projects/<tool>.md`](projects/) instead of adding a central chapter. Start from the [Git case](projects/gitduet.md). Keep a `##` question, one reproducible observation, a reason to stop, an alternative and links to the evidence. Put English before Korean, separated by a horizontal rule. Check that each edition opens the matching tool, language and pilot exercise. Put commands in the linked, tested instructions.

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

## Edit a case and its preview

The [case library](https://fjvbn2003.github.io/duet-lab/cases/) works with scripts disabled. For example, the [Git case](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html) follows a single deleted branch through two different copies. Share the URL of the edition your reader needs. For all cases in a single file, use **Save offline** in the guide.

- Edit the title, observation and stop condition in the [tool Wiki sources](projects/). Separate the question, quick links, observation, **When to stop**, choice, evidence links and contribution links with blank lines. Begin the Korean stop paragraph with **중단할 때**. Pin the first evidence link to the full commit ID of the experiment.
- Take both [values for the figure](observations.json) from the same experiment. Identify the units and when the reads were made. Check both languages against the source. The SQLite figure uses orders 42 and 43 from the first restore exercise.
- Update the [alternative and trade-offs](../duet_lab/alternatives.json) together with the comparison guide. A reviewer should be able to reproduce the conditions, inspect the result on each node and tell which operations must stay blocked.

The build above produces `docs/guide.html`, both editions under `docs/cases/` and `docs/sitemap.xml`. Run the case check after rebuilding. Editing a paragraph below the figure keeps its existing preview.

```sh
python3 -B -m unittest discover -s tests -p test_case_pages.py
```

If the visible preview changes, including the title, result values or style, use Node.js 20+ and Chrome in a disposable checkout. Set `CHROME_BIN` to select a specific executable. Inspect the refreshed 1280×640 PNGs for missing Korean glyphs or clipped text.

```sh
npm --prefix tests/browser ci --ignore-scripts --no-fund --no-audit
node tests/browser/previews.cjs
python3 -B -m unittest discover -s tests -p test_case_pages.py
npm --prefix tests/browser test
```

Review `handbook/previews.json` and any changed sources, HTML, PNGs and sitemap together. Automated layout checks cannot establish that the numbers are correct or that the recovery policy fits an application.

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
