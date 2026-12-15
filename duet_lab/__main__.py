"""Command line for running and replaying the drills."""

import argparse
import json
import signal
import sys
import tempfile
from pathlib import Path

from . import checkpoint, collect, ledger, restore
from .arena import Arena, LabError, preflight, run
from .protocol import TOOLS
from .report import ROOT, publish, read_recording, render, validate
from .sources import load_source, read_pins
from .trials import Trial


def exercise(engines, source, *, recovery=False):
    pins = read_pins(ROOT / "engines.lock.json")
    group = "drills" if recovery else "runs"
    results = {"schema": 1, "docker": preflight(), group: []}
    for engine in engines:
        pin = pins[engine]
        print("Starting %s with %s" % (engine, pin["tag"]), flush=True)
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-lab-") as folder:
            root = Path(folder)
            binary = load_source(pin, root, source=source)
            if run(["docker", "image", "inspect", pin["image"]], accept=(0, 1)).returncode:
                print("  Pulling the pinned image", flush=True)
                run(["docker", "pull", pin["image"]], purpose="docker pull " + pin["tag"], timeout=600)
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
    parser = argparse.ArgumentParser(
        prog="duet-lab", description="Watch a write cross a broken replication link."
    )
    sub = parser.add_subparsers(dest="action", required=True)
    live = sub.add_parser("run", help="run a network partition on a disposable pair in local Docker")
    live.add_argument("engine", choices=[*TOOLS, "all"])
    live.add_argument(
        "--source-dir",
        type=Path,
        metavar="DIR",
        help="development only, execute trusted local DIR/<tool>/bin/<tool> without digest checks",
    )
    live.add_argument("--json", type=Path, metavar="FILE", help="also save machine-readable evidence")
    offline = sub.add_parser(
        "replay", help="render recorded evidence without Docker or a network connection"
    )
    offline.add_argument("recording", type=Path, nargs="?", default=ROOT / "examples" / "results.json")
    for child in (live, offline):
        child.add_argument("--report", type=Path, metavar="FILE", help="write a standalone HTML replay")
        child.add_argument("--replace", action="store_true", help="allow replacement of output files")
    recovery = sub.add_parser(
        "restore",
        help="restore two checkpoints of a disposable pair in isolation",
        description="Restore synthetic data from a disposable pair after removing both live nodes.",
    )
    recovery.add_argument("engine", choices=[*TOOLS, "all"])
    recovery.add_argument("--json", type=Path, metavar="FILE", help="new file for the evidence")
    recovery.add_argument("--report", type=Path, metavar="FILE", help="write a standalone restore replay")
    recovery.set_defaults(source_dir=None, replace=False)
    checkpoint.options(sub)
    collect.options(sub)
    ledger.options(sub)
    args = parser.parse_args()
    if args.action == "checkpoint":
        return checkpoint.command(args, parser)
    if args.action in ("seal", "reconcile"):
        return ledger.command(args)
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
    if args.action in ("run", "restore"):
        data = exercise(
            TOOLS if args.engine == "all" else [args.engine],
            args.source_dir,
            recovery=args.action == "restore",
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
