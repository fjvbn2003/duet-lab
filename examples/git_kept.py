"""Compare a normal gitduet restore with a separate Git archive of kept refs.

Uses only synthetic data under TemporaryDirectory. No input repository is read.
Requires gitduet 18b6ed22. Only the pinned script is copied. No Git remote is contacted.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


COMMIT = "18b6ed221c238f481fea33a2ce40ff99648700ed"
BASELINE = "af7f0e329545125a452b84835e109b6341bf614e15003c44221b0b9264a0c426"
BRANCH = "refs/heads/main"
TAG = "refs/tags/cut/43"
KEPT = "refs/gitduet/kept/"


def expect(value, message):
    if not value:
        raise ValueError(message)


def run_case(root, script, fmt):
    tool = root / "gitduet"
    tool.write_bytes(script)
    src = root / "A"
    b = root / "B.git"
    plain = root / "active.bundle"
    old = root / "earlier.bundle"
    env = dict(
        PATH=os.environ["PATH"], HOME=str(root), TMPDIR=str(root),
        GIT_TEMPLATE_DIR="", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="file",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1",
        GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test", LC_ALL="C",
        GIT_AUTHOR_EMAIL="test@example.invalid", GIT_COMMITTER_EMAIL="test@example.invalid",
        GIT_AUTHOR_DATE="2001-01-01T00:00:00Z", GIT_COMMITTER_DATE="2001-01-01T00:00:00Z",
    )

    def call(*args, code=0, data=None):
        job = subprocess.run([str(i) for i in args], capture_output=True, input=data,
                             env=env, cwd=root, timeout=45)
        if job.returncode != code:
            raise RuntimeError("expected %d, got %d: %s" %
                               (code, job.returncode, job.stderr[:350].decode(errors="replace")))
        return job.stdout.decode().strip()

    def git(repo, *args, **kwargs):
        return call("git", "-c", "core.hooksPath=" + os.devnull, "-c", "gc.auto=0",
                    "-C", repo, *args, **kwargs)

    def duet(*args, **kwargs):
        return call(sys.executable, "-IB", tool, *args, **kwargs)

    def make_b():
        git(root, "init", "--quiet", "--bare", "--initial-branch=main", "--object-format=" + fmt, b)

    def current():
        names = git(b, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
        return dict(x.split() for x in names)

    def bundle_map(path):
        pairs = git(b, "bundle", "list-heads", path).splitlines()
        return {name: oid for oid, name in (s.split() for s in pairs)}

    def write(amount):
        blob = git(src, "hash-object", "-w", "--stdin", data=("43 %d\n" % amount).encode())
        tree = git(src, "mktree", data=("100644 blob %s\treceipt.txt\n" % blob).encode())
        # These are two independent histories in an empty temporary A.
        oid = git(src, "commit-tree", tree, "-m", "receipt %d" % amount)
        git(src, "update-ref", BRANCH, oid)
        # Replace the local test tag in the second history. Nothing is pushed.
        git(src, "tag", "-a", "-f", "cut/43", oid, "-m", "reviewed %d" % amount)
        return {BRANCH: oid, TAG: git(src, "rev-parse", TAG)}

    def replay(source, expected, *extra):
        result = json.loads(duet("plan", source, b, "--json", *extra))
        expect(not result["blocked"], "unexpectedly blocked")
        expect({v["ref"]: v["source"] for v in result["changes"]} == expected, "bad plan")
        duet("apply", source, b, "--approve", result["approval"], *extra)
        duet("verify", source, b)
        return result

    def read(ref):
        return git(b, "show", ref + ":receipt.txt")

    def audit():
        report = json.loads(duet("audit", b, "--json", "--expect-head", BRANCH,
                                 "--expect-sha256", change["standby_sha256"]))
        expect(report["verified"] is True and report["metrics"]["refs"] == 2, "audit failed")
        return report["metrics"]["refs"]

    make_b()
    git(root, "init", "--quiet", "--initial-branch=main", "--object-format=" + fmt, src)
    before = write(700)
    replay(src, before)
    after = write(900)
    rejected = json.loads(duet("plan", src, b, "--json", code=1))
    expect(sorted(rejected["blocked"]) == [BRANCH, TAG], "rewrites should be blocked")
    duet("apply", src, b, "--approve", rejected["approval"], code=1)
    expect(current() == before, "refusal changed B")
    change = replay(src, after, "--replace", BRANCH, "--replace", TAG)
    saved = {v["kept"]: v["current"] for v in change["changes"]}
    branch, tag = [KEPT + r[5:] + "/" + before[r][:12] for r in (BRANCH, TAG)]
    expect(saved == {branch: before[BRANCH], tag: before[TAG]}, "kept names differ")
    expect(current() == {**after, **saved}, "preserved IDs differ")
    git(b, "gc", "--quiet")
    expect(current() == {**after, **saved}, "B changed after gc")
    expect(git(b, "cat-file", "-t", tag) == "tag", "annotation lost")
    expect(read(BRANCH) == read(TAG) == "43 900", "current value differs")
    expect(read(branch) == read(tag) == "43 700", "old value differs")
    meta = json.loads(duet("bundle", b, "--out", plain, "--json"))
    expect(meta["refs"] == 2 and bundle_map(plain) == after, "plain scope differs")
    # Only reviewed names. Avoid including unrelated local namespaces.
    git(b, "bundle", "create", old, *sorted(saved))
    expect(bundle_map(old) == saved, "kept bundle differs from the pre-change record")
    digests = {p.name: sha256(p.read_bytes()).hexdigest() for p in (plain, old)}
    expect(digests[plain.name] == meta["sha256"], "digest differs")
    expect(current() == {**after, **saved}, "B changed during backup")
    # Neither repository is a prerequisite for the restore. Use a new,
    # empty bare repository and fetch only from the two named archives.
    b = root / "restored.git"
    make_b()
    expect(not current(), "expected an empty recovery site")
    duet("verify-bundle", plain, "--expect-sha256", meta["sha256"])
    restored = replay(plain, after)
    expect(change["standby_sha256"] == restored["standby_sha256"], "checkpoint differs")
    expect(current() == after, "plain restore unexpectedly included kept refs")
    rows = {"plain": {"active": audit(), "kept": 0, "current": read(TAG)}}
    for oid in saved.values():
        git(b, "cat-file", "-e", oid, code=1)
    expect(sha256(old.read_bytes()).hexdigest() == digests[old.name], "changed old bundle")
    expect(bundle_map(old) == saved, "archive does not match saved list")
    # Check the bundle in a new repository so missing prerequisites cannot hide.
    with tempfile.TemporaryDirectory(dir=root) as work:
        empty = Path(work)
        git(root, "init", "-q", "--bare", "--object-format=" + fmt, empty)
        git(empty, "bundle", "verify", old)
    git(b, "fetch", "--atomic", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules",
        "--no-auto-maintenance", "--no-prune", "--", old, *[k + ":" + k for k in sorted(saved)])
    git(b, "fsck", "--full", "--strict")
    expect(current() == {**after, **saved}, "restore changed the reviewed map")
    expect(git(b, "cat-file", "-t", tag) == "tag", "old tag was flattened")
    expect(git(b, "rev-parse", tag + "^{commit}") == before[BRANCH], "wrong tag target")
    expect(git(b, "cat-file", "tag", tag).endswith("\nreviewed 700"), "tag text differs")
    expect(read(BRANCH) == read(TAG) == "43 900", "active data changed")
    expect(read(branch) == read(tag) == "43 700", "old data missing")
    rows["both"] = {"active": audit(), "kept": len(saved), "current": read(BRANCH),
                    "previous": read(branch), "tag_kind": git(b, "cat-file", "-t", tag)}
    return dict(format=fmt, git=git(root, "--version"), refused=sorted(rejected["blocked"]),
                before=before, active=after, saved=saved, restore=rows, files=digests,
                checkpoint=change["standby_sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", type=Path, help="path to a reviewed gitduet executable")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if not args.tool.is_file() or args.tool.stat().st_size > 1024 * 1024:
            parser.error("expected a regular file containing gitduet 18b6ed22")
        script = args.tool.read_bytes()
        if sha256(script).hexdigest() != BASELINE:
            parser.error("expected gitduet 18b6ed22. The RC2 and Lab archives contain earlier versions.")
        results = []
        for fmt in ("sha1", "sha256"):
            with tempfile.TemporaryDirectory() as directory:
                results.append(run_case(Path(directory).resolve(), script, fmt))
            expect(not Path(directory).exists(), "cleanup failed")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Restore exercise stopped: {exc}\n")
    if args.json:
        print(json.dumps(dict(commit=COMMIT, source=BASELINE, trials=results), indent=2, sort_keys=True))
    else:
        for one in results:
            for label, r in one["restore"].items():
                print(one["format"], label, "active refs", r["active"], "kept", r["kept"],
                      "receipt", r["current"], "previous", r.get("previous", "absent"))


if __name__ == "__main__":
    main()
