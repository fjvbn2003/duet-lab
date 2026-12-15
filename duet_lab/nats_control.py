"""Compare an established mirror, a new mirror and a reviewed replay on the second NATS server."""

import argparse
import base64
import ipaddress
import json
import os
import re
import runpy
import secrets
import signal
import sys
import tempfile
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from duet_lab import bundle
from duet_lab.arena import Arena, LabError, preflight, run
from duet_lab.protocol import parse_json
from duet_lab.recovery_view import exact
from duet_lab.report import ROOT, publish, read_recording
from duet_lab.sources import fetch

COMMIT = "029f085d8861ae487ac38e8cfd9a1a8e4629b727"
CLIENT_SHA256 = "1ea3db635d13eb4c504d0ce990aad9defab7897c8e530959c894846094ba013f"
IMAGE = "docker.io/library/nats@sha256:558394a23dd3c36f2d3a64b51865fd09908010e80a542cea5e75c2af543ed62a"
RECORDINGS = tuple(
    ROOT / "examples" / ("mirrors" + suffix + ".json") for suffix in ("", ".linux", ".guests")
)
ROLES = ("primary", "replica", "manual", "leaf")
INITIAL = [1, 2, 3]
CURRENT = [1, 3, 5, 6]
EXISTING = [1, 2, 3, 5, 6]


def require(value, message="The two-server JetStream observations disagree."):
    if not value:
        raise LabError(message)


def validate(data):
    try:
        stamp = datetime.fromisoformat(data["recorded_at"])
        require(stamp.tzinfo == timezone.utc)
        require(re.fullmatch(r"(Docker|Podman) [0-9]+\.[0-9]+\.[0-9]+", data["runtime"]))
        require(
            (data["hosts"], data["transport"]) in ((1, "bridge"), (2, "WireGuard"))
            and type(data["hosts"]) is int
        )
        expected = dict(
            schema=1,
            image=IMAGE,
            version="2.15.3",
            commit=COMMIT,
            source_sha256=CLIENT_SHA256,
            recorded_at=data["recorded_at"],
            runtime=data["runtime"],
            hosts=data["hosts"],
            transport=data["transport"],
            separate_servers=True,
            offline_at_a=True,
            stopped_b_during_writes=True,
            before_approval=[],
            approved=INITIAL,
            deletions=[2, 4],
            source=CURRENT,
            existing=EXISTING,
            new=CURRENT,
            reviewed=INITIAL,
            mirror_lag={"existing": 0, "new": 0},
            refused=["source_invalid"],
            audit_messages=3,
        )
        require(exact(data, expected))
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise LabError("Malformed JetStream comparison recording.") from exc


def credentials():
    return {role: secrets.token_hex(24) for role in ROLES}


def config(side, origin, passwords):
    # There is no third server. Only the MIRRORS account participates in the leaf link.
    # Keep ordinary application subjects out of the link in either direction.
    host, _, port = origin.partition(":")
    try:
        require(
            ipaddress.IPv4Address(host).is_private and port.isdecimal() and 1024 <= int(port) <= 65535
        )
    except ValueError as exc:
        raise LabError("Expected an internal address for the leaf link.") from exc
    require(side in ("a", "b") and set(passwords) == set(ROLES))
    require(all(re.fullmatch("[a-f0-9]{48}", value) for value in passwords.values()))
    name = "WEST" if side == "a" else "EAST"

    def user(role):
        return "{user: " + role + ', password: "' + passwords[role] + '"}'

    if side == "a":
        accounts = "SRC { jetstream: true, users: [" + user("primary") + ", " + user("leaf") + "] }"
        link = "leafnodes { port: 7422 }"
    else:
        accounts = (
            "REVIEWED { jetstream: true, users: [" + user("manual") + "] }\n"
            "MIRRORS { jetstream: true, users: [" + user("replica") + "] }"
        )
        link = (
            'leafnodes { remotes: [{ url: "nats://leaf:'
            + passwords["leaf"]
            + "@"
            + origin
            + '", account: "MIRRORS", deny_imports: ["orders.>"], deny_exports: ["orders.>"] }], reconnect: "0.25s" }'
        )
    return (
        f'''server_name: {name}
port: 4222
jetstream {{domain: "{name}", store_dir: "/data"}}
accounts {{
{accounts}
}}
{link}
'''
        + "\n"
    )


class LocalPair:
    def __init__(self, arena):
        self.arena = arena
        self.p = credentials()
        self.addr = {}
        self.ids = {}

    def start(self):
        a = self.arena
        for side in "ab":
            name = a.name(side)
            data = a.root / (side + ".conf")
            data.write_text(config(side, a.ip("a") + ":7422", self.p))
            data.chmod(0o600)
            port = a.port()
            volume = a.volume(side)
            a.claimed.append(name)
            cid = a.docker(
                "create",
                "--pull=never",
                "--label",
                a.label,
                "--name",
                name,
                "--network",
                a.lan(side),
                "-p",
                "127.0.0.1:" + port + ":4222",
                "--security-opt",
                "no-new-privileges",
                "-v",
                volume + ":/data",
                IMAGE,
                "-c",
                "/isolated.conf",
            )
            require(re.fullmatch("[0-9a-f]{64}", cid))
            a.ids[name] = cid
            self.ids[side] = cid
            a.docker("cp", str(data), cid + ":/isolated.conf")
            a.docker("network", "connect", "--ip", a.ip(side), a.link, cid)
            self.addr[side] = "127.0.0.1:" + port
            self.up(side)

    def down(self, side):
        cid = self.ids[side]
        self.arena.docker("stop", "-t", "8", cid)
        require(self.arena.docker("inspect", "--format", "{{.State.Running}}", cid) == "false")

    def up(self, side):
        cid = self.ids[side]
        self.arena.docker("start", cid)
        require(self.arena.docker("port", cid, "4222/tcp") == self.addr[side])


def verify_message(row, seq):
    try:
        require(type(row["seq"]) is int and row["seq"] == seq and row["subject"] == "orders.done")
        require(base64.b64decode(row["data"], validate=True) == f"order-{seq}".encode("ascii"))
    except (ValueError, KeyError, TypeError) as exc:
        raise LabError("Unexpected message in the test stream.") from exc


def wait_for_mirror(client):
    """Read the server's lag independently after verifying all retained payloads."""
    deadline = time.monotonic() + 8
    while True:
        info = client.api("INFO").get("mirror")
        require(isinstance(info, dict) and info.get("name") == "ORDERS" and info.get("error") is None)
        lag = info.get("lag")
        require(type(lag) is int and lag >= 0)
        if lag == 0:
            return lag
        require(time.monotonic() < deadline, "The mirror still reports a lag.")
        time.sleep(0.2)


def readback(client, last, refused):
    """Wait for a known final sequence. Never infer the presence of earlier messages from it."""
    deadline = time.monotonic() + 45
    while True:
        state = client.api("INFO")["state"]
        require(type(state["last_seq"]) is int and type(state["messages"]) is int)
        if state["last_seq"] == last:
            break
        require(time.monotonic() < deadline, "The stream did not reach the expected position.")
        time.sleep(0.2)
    result = []
    for seq in range(1, last + 1):
        try:
            row = client.api("MSG.GET", {"seq": seq})["message"]
        except refused:
            # The count and expected sequence set below also have to agree. An
            # unavailable read of a retained message must never look like a gap.
            continue
        verify_message(row, seq)
        result.append(seq)
    require(state["messages"] == len(result))
    after = client.api("INFO")["state"]
    require(type(after["last_seq"]) is int and type(after["messages"]) is int)
    require((after["messages"], after["last_seq"]) == (len(result), last))
    return result


def connect(pair, api, stack, role, stream="ORDERS", create=None):
    host, port = pair.addr["a" if role == "primary" else "b"].split(":")
    require(host == "127.0.0.1")
    # Endpoint is a small adapter for the pinned wire client. No inherited credentials.
    endpoint = SimpleNamespace(
        host=host,
        port=int(port),
        args=SimpleNamespace(timeout=4),
        tls=False,
        auth={"user": role, "pass": pair.p[role]},
        stream=stream,
    )
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        with ExitStack() as trial:
            try:
                c = api["Client"](endpoint, trial)
                if create:
                    c.api(
                        "CREATE",
                        dict(name=stream, num_replicas=1, storage="file", retention="limits", **create),
                    )
                stack.enter_context(trial.pop_all())
                return c
            except (OSError, api["Refused"]):
                time.sleep(0.15)
    raise LabError("Could not open a test stream.")


def command(pair, tool, *args, status=0):
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"}
    for side, role in (("A", "primary"), ("B", "manual")):
        if side == "A" and args[0] == "audit":
            continue
        env["NATSDUET_" + side + "_USER"] = role
        env["NATSDUET_" + side + "_PASSWORD"] = pair.p[role]
    p = run(
        [sys.executable, "-I", str(tool), *args],
        env=env,
        timeout=35,
        purpose="natsduet " + args[0],
        accept=(status,),
    )
    return parse_json(p.stdout) if "--json" in args else None


def exercise(pair, api, tool, *, runtime, hosts=1):
    regular = {"subjects": ["orders.>"]}
    mirror = {"mirror": {"name": "ORDERS", "external": {"api": "$JS.WEST.API"}}}
    denied = api["Refused"]
    args = ["nats://" + pair.addr[s] + "/ORDERS" for s in "ab"] + ["--allow-plaintext"]
    with ExitStack() as stack:
        src = connect(pair, api, stack, "primary", create=regular)
        version = src.version

        def publish_one(seq):
            ack = src.request("orders.done", f"order-{seq}".encode("ascii"))
            require(ack["stream"] == "ORDERS" and type(ack["seq"]) is int and ack["seq"] == seq)

        with ExitStack() as first:
            dst = connect(pair, api, first, "manual", create=regular)
            warm = connect(pair, api, first, "replica", "WARM", mirror)
            require(
                src.identity != dst.identity == warm.identity
                and src.version == dst.version == warm.version
            )
            for i in INITIAL:
                publish_one(i)
            require(readback(warm, 3, denied) == INITIAL)
            empty = readback(dst, 0, denied)
            require(not empty)
            plan = command(pair, tool, "plan", *args, "--json")
            require(plan["first_pending"] == 1 and plan["last_pending"] == 3)
            apply = ("apply", *args, "--isolated", "--approve", plan["approval"])
            command(pair, tool, *apply)
            command(pair, tool, "verify", *args)
            approved = readback(dst, 3, denied)
            require(approved == INITIAL)
        pair.down("b")
        publish_one(4)
        publish_one(5)
        deleted = []
        for seq in (2, 4):
            require(src.api("MSG.DELETE", {"seq": seq})["success"] is True)
            deleted.append(seq)
        publish_one(6)
        source = readback(src, 6, denied)
        pair.up("b")
        warm = connect(pair, api, stack, "replica", "WARM")
        dst = connect(pair, api, stack, "manual")
        require(src.identity != dst.identity == warm.identity)
        existing = readback(warm, 6, denied)
        cold = connect(pair, api, stack, "replica", "COLD", mirror)
        new = readback(cold, 6, denied)
        mirror_lag = {"existing": wait_for_mirror(warm), "new": wait_for_mirror(cold)}
        fault = command(pair, tool, "check", *args, "--json", status=1)
        require(fault["healthy"] is False and fault["nodes"] == dict(a=True, b=True))
        command(pair, tool, "plan", *args, status=1)
        command(pair, tool, *apply, status=1)
        reviewed = readback(dst, 3, denied)
        # Check all three sets again while the publisher is unavailable.
        pair.down("a")
        for client, last, expected in ((warm, 6, existing), (cold, 6, new), (dst, 3, reviewed)):
            require(readback(client, last, denied) == expected)
        result = command(
            pair,
            tool,
            "audit",
            args[1],
            "--allow-plaintext",
            "--expect-sha256",
            plan["standby_sha256"],
            "--json",
        )
        require(result["verified"] is True)
    data = dict(
        schema=1,
        recorded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        runtime=runtime,
        hosts=hosts,
        transport="WireGuard" if hosts == 2 else "bridge",
        image=IMAGE,
        commit=COMMIT,
        source_sha256=CLIENT_SHA256,
        version=version,
        separate_servers=True,
        before_approval=empty,
        approved=approved,
        stopped_b_during_writes=True,
        deletions=deleted,
        source=source,
        existing=existing,
        new=new,
        reviewed=reviewed,
        mirror_lag=mirror_lag,
        offline_at_a=True,
        refused=fault["reasons"],
        audit_messages=result["metrics"]["messages"],
    )
    validate(data)
    return data


def load_tool(root, directory=None, digest=None):
    if directory is None:
        data = fetch(f"https://raw.githubusercontent.com/fjvbn2003/natsduet/{COMMIT}/bin/natsduet")
    else:
        data = bundle.drill_files(directory, digest, ["natsduet"])["bin/natsduet"]
    bundle.check_file("natsduet", data, CLIENT_SHA256)
    tool = root / "natsduet"
    tool.write_bytes(data)
    return tool, runpy.run_path(str(tool))


def record(directory, digest):
    runtime = preflight()
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-mirror-") as folder:
        root = Path(folder)
        tool, api = load_tool(root, directory, digest)
        if run(["docker", "image", "inspect", IMAGE], accept=(0, 1)).returncode:
            require(directory is None, "Stage the pinned NATS image before starting the offline drill.")
            run(["docker", "pull", IMAGE], timeout=500)
        try:
            with Arena(root, "nats") as arena:
                pair = LocalPair(arena)
                pair.start()
                return exercise(pair, api, tool, runtime="Docker " + runtime)
        except (api["Refused"], KeyError, IndexError, TypeError) as exc:
            raise LabError("Unexpected response from the test service.") from exc


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--record", type=Path, help="run two temporary NATS servers on the local Docker engine"
    )
    parser.add_argument(
        "--bundle-dir", type=Path, help="run with a reviewed bundle and a preloaded NATS image"
    )
    parser.add_argument("--expect-sha256", help="independent bundle SHA-256")
    args = parser.parse_args()
    if (args.bundle_dir is None) != (args.expect_sha256 is None) or (
        args.bundle_dir is not None and not args.record
    ):
        parser.error("use the bundle directory with --record and --expect-sha256")
    if args.record:
        if os.path.lexists(args.record) or not args.record.parent.is_dir():
            parser.error("choose a new recording in an existing directory")
        signal.signal(signal.SIGTERM, interrupt)
        data = record(args.bundle_dir, args.expect_sha256)
        publish(args.record, json.dumps(data, indent=2) + "\n")
        rows = [data]
    else:
        rows = [read_recording(path) for path in RECORDINGS]
        require([r.get("hosts") if isinstance(r, dict) else None for r in rows] == [1, 1, 2])
    for row in rows:
        validate(row)
        print(row["runtime"], row["transport"], "· NATS", row["version"])
        for k in ("source", "existing", "new", "reviewed"):
            print(f"{k:>10}", *row[k])
        print("Reported lag", row["mirror_lag"])
    print("The existing mirror retained 2. No copy received 4. The reviewed replay stopped at 3.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, LabError, KeyboardInterrupt) as exc:
        print(
            f"JetStream exercise stopped. {exc if isinstance(exc, LabError) else 'Check the local inputs and Docker.'}",
            file=sys.stderr,
        )
        sys.exit(1)
