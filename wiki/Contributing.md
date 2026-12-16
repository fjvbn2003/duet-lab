[Duet Lab](https://github.com/fjvbn2003/duet-lab/wiki) · [한국어](https://github.com/fjvbn2003/duet-lab/wiki/Contributing-KO)

## Make a first contribution

### Start with a Wiki translation

Open the [English](https://github.com/fjvbn2003/duet-lab/blob/main/wiki/First-restore.md) and [Korean](https://github.com/fjvbn2003/duet-lab/blob/main/wiki/First-restore-KO.md) editions. Can a newcomer get the same result with either one? To fix a typo, edit the source in your fork and send a pull request to `main`. You need no Wiki write access.

1. **Start in the right folder.** Use `Duet`. Stop if the exercise asks for a real account or service data.
2. **Copy only commands.** Use the shell block from the [first exercise](https://github.com/fjvbn2003/duet-lab/wiki/First-restore). Separate it from the five lines of expected output and any shell prompt.
3. **Check the result and the stop condition.** Order 43 should be absent on the first restore and the stale snapshot should be refused. If the new snapshot still lacks 43, leave the exercise incomplete.
4. [Rebuild the guide](https://github.com/fjvbn2003/duet-lab/blob/main/handbook/README.md), inspect the generated output and describe the first confusing step and your result using synthetic data in the PR.

### Pick a small, reproducible case

Complete the [exercise](https://fjvbn2003.github.io/duet-lab/manual.html) using only a keyboard, or model a receipt arriving after a timeout. Check [existing issues](https://github.com/fjvbn2003/duet-lab/issues) first. Use the tool's repository for client changes and Duet Lab for comparisons and cross-tool exercises.

Clone your fork and add `upstream` as described in [Branches and releases](https://github.com/fjvbn2003/duet-lab/blob/main/BRANCHING.md). These commands run from the **Lab** root.

```sh
git fetch upstream main
git switch -c test/late-receipt upstream/main
python3 -B -m unittest discover -s tests
python3 -B examples/acknowledgements.py
```

1. Use one short-lived branch per change. Reproduce the failure, fix it and run the same test again. Preserve recorded measurements.
2. Open a focused PR from your fork to `main`. Drafts are welcome. Include reproduction steps, before and after results, data risks and a rollback path.
3. Cover refusals and interrupted retries for recovery behavior. Ask for a second review on authentication, storage formats and role transitions.
4. For Wiki edits, update both languages in the [central pages](https://github.com/fjvbn2003/duet-lab/tree/main/wiki) or the [case for your tool](https://github.com/fjvbn2003/duet-lab/tree/main/handbook/projects). Follow the [build instructions](https://github.com/fjvbn2003/duet-lab/blob/main/handbook/README.md) and include `docs/guide.html` in the same PR. A page title and corrected wording in an issue are enough for a typo.

For first-use feedback, see the end of the [pilot](https://github.com/fjvbn2003/duet-lab/wiki/Pilot) and use **Try a restore** (`tryout.yml`). Keep internal worksheets private.

[Full contributor guide](https://github.com/fjvbn2003/duet-lab/blob/main/CONTRIBUTING.md) · [Public CI](https://github.com/fjvbn2003/duet-lab/actions/workflows/ci.yml) · [Report a security issue privately](https://github.com/fjvbn2003/duet-lab/blob/main/SECURITY.md)

Keep keys, private addresses, customer records and internal logs out of public reports. Use a disposable host for container exercises.

---

[Troubleshoot a failed step](https://github.com/fjvbn2003/duet-lab/wiki/Troubleshooting)
