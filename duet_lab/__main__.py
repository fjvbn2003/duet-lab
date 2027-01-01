"""Command line for running and replaying the drills."""

import argparse
import json
import signal
import sys
import tempfile
from pathlib import Path

from . import (
    bundle,
    checkpoint,
    clients,
    collect,
    deploy,
    first_run,
    identify,
    ledger,
    restore,
    standby,
    window,
)
from .arena import Arena, LabError, preflight, run
from .arguments import Once
from .protocol import TOOLS
from .report import ROOT, publish, read_recording, render, validate
from .sources import load_source, read_pins
from .trials import Trial


def ensure_image(pin, *, local_only=False):
    if run(["docker", "image", "inspect", pin["image"]], accept=(0, 1)).returncode:
        if local_only:
            raise LabError("Stage the pinned Docker image before this drill. Missing " + pin["image"])
        print("  Pulling the pinned image", flush=True)
        run(["docker", "pull", pin["image"]], purpose="docker pull " + pin["tag"], timeout=600)


def compare_replication(engine):
    from datetime import datetime, timezone

    if engine == "postgres":
        from .postgres_control import check_recording, compare

        field = "policies"
    else:
        from .seaweed_control import check_recording, compare

        field = "runs"

    pin = read_pins(ROOT / "engines.lock.json")[engine]
    result = dict(
        schema=3 if engine == "postgres" else 1,
        docker=preflight(),
        image=pin["image"],
        source=pin["commit"],
        observed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-lab-") as folder:
        root = Path(folder)
        binary = load_source(pin, root)
        ensure_image(pin)
        result[field] = compare(root, binary, pin["image"])
    check_recording(result, pin)
    if engine == "seaweedfs":
        return result
    print(
        "Policy              Client response       A and B during cut     B after response   After reconnect"
    )
    for row in result["policies"]:
        print(
            f"{row['mode']:<20}{row['ack']:<22}{' / '.join(row['during']):<23}{row['first_read_b']:<19}{' / '.join(row['after'])}"
        )
        if row["mode"] == "statement_timeout":
            print(
                f"  The 5 s query limit stopped a sleep. The INSERT was still waiting for replay after {row['wait_observed_ms']} ms."
            )
        if row["mode"] == "cancel_wait":
            print("  Exit 0 with a warning. B did not confirm this commit before the client returned.")
            print(
                "  After recovery, reusing 2 added no rows. Using 3 left two copies of v2 on each node."
            )
    return result


def exercise(engines, source, *, recovery=False, bundled=None):
    pins = clients.live_pins()
    group = "drills" if recovery else "runs"
    results = {"schema": 1, "docker": preflight(), group: []}
    if bundled is not None:
        for engine in engines:
            ensure_image(pins[engine], local_only=True)
    for engine in engines:
        pin = pins[engine]
        print("Starting %s with %s" % (engine, pin["tag"]), flush=True)
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-lab-") as folder:
            root = Path(folder)
            binary = load_source(pin, root, source=source, bundled=bundled)
            if bundled is None:
                ensure_image(pin)
            if recovery:
                result = restore.drill(root, engine, binary, pin["image"])
            else:
                with Arena(root, engine) as arena:
                    print("  Disposable Docker resources named %s-*" % arena.prefix, flush=True)
                    trial = Trial(arena, binary, pin["image"])
                    trial.start()
                    result = trial.exercise()
            result.update(engine=engine, source="local" if source else pin["commit"], image=pin["image"])
            results[group].append(result)
            print("  %s verify passed. Test resources removed." % pin["tool"], flush=True)
    if recovery:
        from .recovery_view import validate_drills

        validate_drills(results)
    else:
        validate(results)
    return results


def main():
    # argparse may inspect the terminal for color support before parsing any option.
    if getattr(sys.stdout, "closed", False):
        raise LabError("Cannot start with closed standard output. Check the output destination.")
    parser = argparse.ArgumentParser(
        prog="duet-lab", description="Watch a write cross a broken replication link."
    )
    sub = parser.add_subparsers(dest="action", required=True)
    live = sub.add_parser("run", help="run a network partition on a disposable pair in local Docker")
    live.add_argument("engine", choices=[*TOOLS, "all"])
    live.add_argument(
        "--source-dir",
        action=Once,
        type=Path,
        metavar="DIR",
        help="development only, execute trusted local DIR/<tool>/bin/<tool> without digest checks",
    )
    live.add_argument(
        "--json", action=Once, type=Path, metavar="FILE", help="also save machine-readable evidence"
    )
    offline = sub.add_parser(
        "replay", help="render recorded evidence without Docker or a network connection"
    )
    offline.add_argument("recording", type=Path, nargs="?", default=ROOT / "examples" / "results.json")
    for child in (live, offline):
        child.add_argument(
            "--report", action=Once, type=Path, metavar="FILE", help="write a standalone HTML replay"
        )
        child.add_argument("--replace", action="store_true", help="allow replacement of output files")
    recovery = sub.add_parser(
        "restore",
        help="restore two checkpoints of a disposable pair in isolation",
        description="Restore synthetic data from a disposable pair after removing both live nodes.",
    )
    recovery.add_argument("engine", choices=[*TOOLS, "all"])
    recovery.add_argument("--json", action=Once, type=Path, metavar="FILE", help="new file for the evidence")
    recovery.add_argument(
        "--report", action=Once, type=Path, metavar="FILE", help="write a standalone restore replay"
    )
    recovery.set_defaults(source_dir=None, replace=False)
    for child in (live, recovery):
        child.add_argument(
            "--bundle-dir",
            action=Once,
            type=Path,
            help="use verified, unpacked tools and preloaded engine images",
        )
        child.add_argument("--expect-sha256", action=Once, help="expected archive SHA-256 for --bundle-dir")
    control = sub.add_parser(
        "compare-postgres", help="compare streaming replication and pgduet in local Docker"
    )
    control.add_argument(
        "--json", action=Once, type=Path, metavar="FILE", help="new file for the observations"
    )
    control.set_defaults(replace=False, report=None)
    files = sub.add_parser(
        "compare-seaweedfs",
        help="interrupt new local Docker filers and compare heartbeats with stored bodies",
    )
    files.add_argument("--json", action=Once, type=Path, metavar="FILE", help="new observations file")
    files.set_defaults(replace=False, report=None)
    sqlite = sub.add_parser(
        "compare-sqlite", help="compare two backup requests with a local Litestream history"
    )
    sqlite.add_argument(
        "--litestream", action=Once, type=Path, required=True, help="trusted Litestream binary path"
    )
    origin = sqlite.add_mutually_exclusive_group(required=True)
    origin.add_argument("--fetch", action="store_true", help="fetch, check and run the pinned sqliteduet")
    origin.add_argument(
        "--checkouts", action=Once, type=Path, help="use DIR/sqliteduet/bin/sqliteduet offline"
    )
    sqlite.add_argument(
        "--json", action=Once, type=Path, metavar="FILE", help="new file for verified restore results"
    )
    sqlite.set_defaults(replace=False, report=None)
    bundle.options(sub)
    deploy.options(sub)
    first_run.options(sub)
    identify.options(sub)
    checkpoint.options(sub)
    collect.options(sub)
    ledger.options(sub)
    window.options(sub)
    standby.options(sub)
    args = parser.parse_args()
    if args.action == "identify":
        return identify.command(args)
    if args.action == "doctor":
        return first_run.doctor(args)
    if args.action == "demo":
        return first_run.demo(args)
    if args.action == "deploy":
        return deploy.command(args)
    if args.action == "bundle":
        return bundle.command(args)
    if args.action == "checkpoint":
        return checkpoint.command(args, parser)
    if args.action in ("seal", "reconcile", "inspect-survivor"):
        return ledger.command(args)
    if args.action == "audit-standby":
        return standby.command(args)
    if args.action == "audit-window":
        return window.command(args, parser)
    if args.action == "collect":
        return collect.collect(args, parser)
    if args.action == "replay" and not args.report:
        args.report = Path("report.html")
    paths = [p for p in (getattr(args, "json", None), args.report) if p]
    if len({p.resolve() for p in paths}) < len(paths):
        parser.error("use a separate path for each output")
    if args.action == "replay" and args.recording.resolve() == args.report.resolve():
        parser.error("report would overwrite the recording")
    for path in paths:
        if not path.parent.is_dir() or path.is_dir():
            parser.error("choose a file in an existing output directory")
        if (path.is_symlink() or path.exists()) and not args.replace:
            parser.error("output %s exists. Choose a new path" % path)
    if args.action in ("compare-postgres", "compare-seaweedfs", "compare-sqlite"):
        if args.action != "compare-sqlite":
            data = compare_replication(args.action.split("-")[1])
        else:
            from .sqlite_control import compare

            data = compare(args.litestream, args.checkouts)
            print("Restored order IDs")
            for key in ("first_snapshot", "second_snapshot", "intermediate", "latest"):
                print(f"  {key:<20} {data[key]}")
        if args.json:
            publish(args.json, json.dumps(data, indent=2) + "\n", False)
        return 0
    if args.action in ("run", "restore"):
        engines = TOOLS if args.engine == "all" else [args.engine]
        bundled = None
        if (args.bundle_dir is None) != (args.expect_sha256 is None):
            parser.error("use --bundle-dir and --expect-sha256 together")
        if args.bundle_dir is not None:
            if args.source_dir is not None:
                parser.error("--source-dir cannot override a verified bundle")
            bundled = bundle.drill_files(args.bundle_dir, args.expect_sha256, [TOOLS[e] for e in engines])
        data = exercise(
            engines,
            args.source_dir,
            recovery=args.action == "restore",
            bundled=bundled,
        )
        if args.json:
            publish(args.json, json.dumps(data, indent=2) + "\n", args.replace)
            print("Saved %s" % args.json)
    else:
        data = read_recording(args.recording)
    if args.report:
        publish(args.report, render(data), args.replace)
        print("Open %s in your browser." % args.report.resolve())


def entrypoint():
    def interrupted(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        return main() or 0
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except (LabError, OSError, ValueError) as exc:
        print("duet-lab: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(entrypoint())
