"""Bind each client observation to a different trusted key and the operator's fresh request."""

import argparse
import re
import subprocess
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from . import deploy_compare as reports
from .arena import LabError
from .bundle import require
from .ledger import LABEL, snapshot
from .protocol import parse_json

NAMESPACE = "duet-client-status@fjvbn2003.github.io"
KIND = "duet-client-status"
FIELDS = {"schema", "kind", "pair", "node", "challenge", "observed_at", "status"}
# A single plain public key, never a certificate, allowed-signers rule or list of alternatives.
PUBLIC = re.compile(
    rb"(ssh-ed25519|ecdsa-sha2-nistp(?:256|384|521)|ssh-rsa)[ \t]+"
    rb"([A-Za-z0-9+/]+={0,2})(?:[ \t][^\0\r\n]*)?\r?\n?"
)


def challenge(value):
    if not reports.SHA256.fullmatch(value) or value == "0" * 64:
        raise argparse.ArgumentTypeError("Generate a new challenge of 64 lowercase hex digits.")
    return value


def pair(value):
    if not LABEL.fullmatch(value):
        raise argparse.ArgumentTypeError("Choose a single pair label of up to 64 characters.")
    return value


def age(value):
    if not value.isascii() or not value.isdecimal() or not 0 < int(value) < 2**53:
        raise argparse.ArgumentTypeError("Specify a positive whole number of seconds.")
    return int(value)


def options(commands):
    capture = commands.add_parser(
        "capture",
        allow_abbrev=False,
        help="print a local client observation to sign separately",
        description="Print unsigned JSON. Review the node, pair and new challenge before signing it.",
    )
    capture.add_argument("--root", action=reports.Once, type=Path, required=True, help="deployment root")
    capture.add_argument("--node", action=reports.Once, choices=("a", "b"), required=True)
    compare = commands.add_parser(
        "compare-signed",
        allow_abbrev=False,
        help="check two signed observations and the approved tar",
        description=(
            "Verify each report with its adjacent .sig and independently provisioned public key. "
            "Use a fresh challenge per collection. No signer, service or remote host is contacted."
        ),
    )
    reports.inputs(compare, "deploy capture")
    for cmd in (capture, compare):
        cmd.add_argument("--pair", action=reports.Once, type=pair, required=True, help="pair label")
        cmd.add_argument(
            "--challenge",
            action=reports.Once,
            type=challenge,
            required=True,
            help="same fresh 32-byte request for both nodes, encoded as lowercase hex",
        )
    for side in ("a", "b"):
        compare.add_argument(
            f"--{side}-key",
            action=reports.Once,
            type=Path,
            required=True,
            metavar="FILE",
            help=f"trusted OpenSSH public key for {side.upper()}, provisioned separately",
        )
    compare.add_argument(
        "--max-age-seconds",
        action=reports.Once,
        type=age,
        required=True,
        help="oldest acceptable observation at the end of verification",
    )
    compare.add_argument(
        "--revoked-keys",
        action=reports.Once,
        type=Path,
        help="trusted OpenSSH revoked keys or KRL",
    )


def observation(args, status, started):
    return {
        "schema": 1,
        "kind": KIND,
        "pair": args.pair,
        "node": args.node,
        "challenge": args.challenge,
        "observed_at": started,
        "status": status,
    }


def bounded(stack, path, limit):
    stream = stack.enter_context(snapshot(path))
    data = stream.read(limit + 1)
    require(0 < len(data) <= limit, "A required input is empty or too large.")
    return data


def openssh(argv, data):
    try:
        return subprocess.run(
            ["ssh-keygen", *argv],
            input=data,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=15,
        ).stdout
    except FileNotFoundError as exc:
        raise LabError("Install OpenSSH ssh-keygen with -Y verify.") from exc
    except (subprocess.SubprocessError, OSError) as exc:
        raise LabError("OpenSSH could not verify the public key or signature.") from exc


def signer(key):
    fields = PUBLIC.fullmatch(key)
    require(fields, "Expected one plain OpenSSH public key.")
    public = b" ".join(fields.groups()) + b"\n"
    # Use OpenSSH's fingerprint even when the files have different names or comments.
    line = openssh(["-l", "-E", "sha256", "-f", "-"], public).split()
    require(
        len(line) >= 2 and re.fullmatch(rb"SHA256:[A-Za-z0-9+/]{43}", line[1]),
        "OpenSSH did not return a public key fingerprint.",
    )
    return public, line[1].decode("ascii")


def verify_node(stack, tmp, args, side, revoked):
    path = getattr(args, side)
    raw = bounded(stack, path, 32 << 10)
    signature = bounded(stack, Path(str(path) + ".sig"), 64 << 10)
    key, fingerprint = signer(bounded(stack, getattr(args, side + "_key"), 16 << 10))
    # Neither the report nor the signer controls a path, identity, option or namespace.
    signers = tmp / (side + ".allowed")
    sig = tmp / (side + ".sig")
    signers.write_bytes(side.encode("ascii") + b" " + key)
    sig.write_bytes(signature)
    openssh(
        ["-Y", "verify", "-n", NAMESPACE, "-I", side, "-f", signers, "-s", sig, *revoked],
        raw,
    )
    doc = parse_json(raw.decode("utf-8"))
    require(isinstance(doc, dict) and set(doc) == FIELDS, "Expected a client observation.")
    require(
        type(doc["schema"]) is int
        and doc["schema"] == 1
        and doc["kind"] == KIND
        and doc["pair"] == args.pair
        and doc["node"] == side
        and doc["challenge"] == args.challenge,
        "The observation does not belong to this node, pair or request.",
    )
    issued = doc["observed_at"]
    require(type(issued) is int and issued > 0, "Invalid observation time.")
    return reports.validate_status(doc["status"]), {"signer": fingerprint, "observed_at": issued}


def compare(args):
    pin, expected = reports.approved(args)
    rows, evidence = {}, {}
    with ExitStack() as stack, tempfile.TemporaryDirectory(prefix="duet-clients-") as work:
        tmp = Path(work).resolve()
        revoked = []
        if args.revoked_keys is not None:
            path = tmp / "revoked"
            path.write_bytes(bounded(stack, args.revoked_keys, 16 << 20))
            revoked = ["-r", path]
        for side in ("a", "b"):
            try:
                rows[side], evidence[side] = verify_node(stack, tmp, args, side, revoked)
            except (OSError, UnicodeError) as exc:
                raise LabError(f"Cannot read the signed inputs for {side.upper()}.") from exc
            except LabError as exc:
                raise LabError(f"Invalid signed inputs for {side.upper()}. {exc}") from exc
        require(evidence["a"]["signer"] != evidence["b"]["signer"], "Use different keys for A and B.")

    # Neither observation can age out while the other signature is being checked.
    now = int(time.time())
    result = reports.result_for(rows["a"], rows["b"], pin, expected)
    result.update(scope="signed-client-status", pair=args.pair, challenge=args.challenge, checked_at=now)
    for side, details in evidence.items():
        elapsed = now - details["observed_at"]
        require(0 <= elapsed <= args.max_age_seconds, f"{side.upper()} is stale or dated in the future.")
        result["nodes"][side].update(details, age_seconds=elapsed)
    return result
