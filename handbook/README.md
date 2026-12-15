# Improve the Duet Wiki

[한국어](README.ko.md) · [Read online](https://fjvbn2003.github.io/duet-lab/guide.html?lang=en) · [GitHub Wiki](https://github.com/fjvbn2003/duet-lab/wiki)

To read offline, open the guide and choose **Save offline** near the title or **Save this guide** at the bottom. Open the saved HTML file. Try both backups, change the language, search and print without a server. Links marked ↗ require a connection. The single file contains the instructions and example. Download and verify the [prerelease](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.1) separately to run the tools.

## Correct a page in a pull request

1. Create a short branch from the current `main` in your [fork](../BRANCHING.md). No access to the Wiki repository is required.
2. Edit the [Markdown](../wiki/) in both languages. Keep the corresponding `-KO` page and English page together. For new pages, link both editions from `Home.md` and `_Sidebar.md` and check the previous and next links. Top-level pages use the first two lines for navigation and spacing, a `##` title, `###` sections and a footer below a horizontal rule.
3. Write fenced examples using `sh` or `text`. Keep shell commands aligned across languages apart from the language flag. Use full HTTPS links. Never paste a credential, a real host name or production output.
4. Regenerate `docs/guide.html` and include it with the Markdown in one PR. Test the browser example and any changed commands with synthetic inputs on a disposable system. Explain what someone should see when the exercise **fails**.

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
git diff --check
```

Review the diff. The temporary directory contains the environment and can be discarded. The source check verifies navigation, shell examples, linked chapters, the Wiki digest and embedded assets. CI also rebuilds the HTML from scratch and exercises it [offline in Chrome](../tests/browser/pages.test.cjs). These checks cannot detect a misleading explanation or prove a real restore.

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

Push a normal fast-forward update only after the comparison passes. Recheck the public pages, language switches, links and offline download as a signed-out visitor. Never give an untrusted PR credentials for publishing.
