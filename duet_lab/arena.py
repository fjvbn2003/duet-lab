"""Scope every Docker action to one disposable run."""

import errno
import json
import os
import re
import secrets
import signal
import socket
import subprocess
from pathlib import Path


class LabError(Exception):
    """Safe to show in a terminal. No command arguments or raw server logs."""


def run(argv, *, timeout=60, env=None, cwd=None, accept=(0,), purpose=None, stdin=None):
    label = purpose or Path(argv[0]).name
    try:
        p = subprocess.Popen(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            cwd=cwd,
            env=env,
            start_new_session=True,
            errors="replace",
        )
    except OSError as exc:
        raise LabError("Could not start %s. Is it installed?" % label) from exc
    try:
        out, err = p.communicate(stdin, timeout=timeout)
    except BaseException as exc:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.communicate()
        if isinstance(exc, subprocess.TimeoutExpired):
            raise LabError("%s timed out after %s seconds" % (label, timeout)) from exc
        raise
    if p.returncode not in accept:
        raise LabError("%s failed (exit %d)" % (label, p.returncode))
    return subprocess.CompletedProcess(argv, p.returncode, out.strip(), err.strip())


def preflight():
    host = os.getenv("DOCKER_HOST") if not os.getenv("DOCKER_CONTEXT") else None
    if not host:
        host = run(
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            timeout=10,
            purpose="docker context inspect",
        ).stdout
    if not host.startswith("unix://"):
        raise LabError("Choose a local Docker context with a Unix socket before running the lab.")
    version = run(
        ["docker", "version", "-f", "{{.Server.Version}}"], timeout=15, purpose="Docker engine connection"
    ).stdout
    return version


class Arena:
    """One link network for replication and separate client access during outages."""

    def __init__(self, root, engine):
        self.root = root
        self.engine = engine
        self.prefix = "duet-lab-" + secrets.token_hex(8)
        self.link = self.prefix + "-link"
        self.networks = {}
        self.volumes = set()
        self.ids = {}
        self.claimed = []
        self.etcd_bootstrap_image = None
        self.ports = set()
        self.label = "io.github.fjvbn2003.duet-lab=" + self.prefix
        self.env = {
            k: v
            for k, v in os.environ.items()
            if "DUET_" not in k and not k.startswith(("PG", "POSTGRES_"))
        }
        self.env.setdefault("DOCKER_CONFIG", str(Path.home() / ".docker"))
        self.env["HOME"] = str(root)
        self.env["NO_PROXY"] = self.env["no_proxy"] = "localhost,127.0.0.1"

    def __enter__(self):
        try:
            self.prepare()
        except BaseException:
            self.cleanup()
            raise
        return self

    def __exit__(self, exc_type, exc, traceback):
        try:
            self.cleanup()
        except LabError as cleanup:
            if isinstance(exc, LabError):
                raise LabError(f"{exc}. {cleanup}") from None
            raise

    def name(self, node):
        return self.prefix + "-" + node

    def lan(self, side):
        # Postgres uses one psql client to manage both nodes on a separate network.
        return self.prefix + ("-admin" if self.engine == "postgres" else "-lan-" + side)

    def port(self):
        # Only the filer and Keeper require a known port before starting.
        # Host port 0 can overlap an outbound connection in Docker Desktop's VM.
        # Stay below the usual ephemeral ranges on both sides. The final
        # Docker bind can still fail, so never fall back to a wider interface.
        for _ in range(32):
            port = 12000 + secrets.randbelow(16000)
            if port in self.ports:
                continue
            with socket.socket() as sock:
                try:
                    sock.bind(("127.0.0.1", port))
                except OSError as exc:
                    if exc.errno in (errno.EADDRINUSE, errno.EACCES):
                        continue
                    raise
            self.ports.add(port)
            return str(port)
        raise LabError("No available loopback port found for the client probe.")

    def docker(self, *args, **options):
        return run(
            ["docker", *args], env=self.env, cwd=self.root, purpose="docker " + args[0], **options
        ).stdout

    def ip(self, node):
        return self.base + str({"a": 2, "b": 3, "a-keeper": 4, "b-keeper": 5}[node])

    def prepare(self):
        # Random names are never permission to reuse an existing object.
        for kind in ("container", "network", "volume"):
            names = self.docker(
                kind,
                "ls",
                *(["-a"] if kind == "container" else []),
                "--format",
                "{{.Names}}" if kind == "container" else "{{.Name}}",
            )
            if self.prefix in names:
                raise LabError("The run name is in use. Try again.")
        for name in (self.link, self.lan("a"), self.lan("b")):
            if name in self.networks:
                continue
            options = ["--internal"] if name == self.link else []
            # Docker requires an explicit subnet to reconnect static addresses.
            for _ in range(6):
                base = "10.%d.%d." % (secrets.randbelow(256), secrets.randbelow(256))
                result = run(
                    [
                        "docker",
                        "network",
                        "create",
                        "--label",
                        self.label,
                        *options,
                        "--subnet",
                        base + "0/28",
                        name,
                    ],
                    accept=(0, 1),
                    env=self.env,
                )
                if result.returncode == 0:
                    self.networks[name] = result.stdout
                    if name == self.link:
                        self.base = base
                    break
                if "overlap" not in result.stderr.lower():
                    raise LabError("Could not create a dedicated Docker bridge.")
            else:
                raise LabError("No unused /28 subnet found for a Docker bridge.")

    def volume(self, node):
        name = self.name(node) + "-data"
        self.docker("volume", "create", "--label", self.label, name)
        self.check_volume(name)
        self.volumes.add(name)
        return name

    def check_volume(self, name):
        # Docker volume create may return a pre-existing local volume unchanged.
        try:
            labels = json.loads(self.docker("volume", "inspect", "-f", "{{json .Labels}}", name))
            key, value = self.label.split("=", 1)
            if isinstance(labels, dict) and labels.get(key) == value:
                return
        except ValueError:
            pass
        raise LabError("Cannot confirm ownership of volume " + name)

    def _owns_etcd_bootstrap(self, info):
        # The first, private etcd container has no run network. Match the exact
        # launch and both mounts, then recheck the run label on its data volume.
        if self.engine != "etcd" or not self.etcd_bootstrap_image:
            return False
        volume = self.name("a-data")
        host = info.get("HostConfig") or {}
        config = info.get("Config") or {}
        mounts = info.get("Mounts")
        if not (
            volume in self.volumes
            and isinstance(host, dict) and isinstance(config, dict)
            and isinstance(info.get("Id"), str) and re.fullmatch("[0-9a-f]{64}", info["Id"])
            and config.get("Image") == self.etcd_bootstrap_image
            and info.get("Path") == "etcd"
            and info.get("Args") == ["--config-file", "/etc/etcdduet/init.json"]
            and host.get("NetworkMode") == "none"
            and host.get("Privileged") is False
            and not host.get("PortBindings")
            and isinstance(mounts, list) and len(mounts) == 2
            and all(isinstance(m, dict) for m in mounts)
        ):
            return False
        paths = {m.get("Destination"): m for m in mounts if isinstance(m.get("Destination"), str)}
        data = paths.get("/etcd-data", {})
        certs = paths.get("/etc/etcdduet", {})
        source = self.root / "conf-a" / "mount"
        if not (
            data.get("Type") == "volume" and data.get("Name") == volume and data.get("RW") is True
            and certs.get("Type") == "bind" and certs.get("RW") is False
            and certs.get("Source") in (str(source), str(self.root.resolve() / "conf-a" / "mount"))
        ):
            return False
        self.check_volume(volume)
        return True

    def owns(self, info):
        name = info["Name"].lstrip("/")
        if name == self.name("a-init"):
            return self._owns_etcd_bootstrap(info)
        if name in (self.name("restore"), self.name("unpack")):
            host = info.get("HostConfig", {})
            labels = info.get("Config", {}).get("Labels") or {}
            key, expected = self.label.split("=", 1)
            return (
                labels.get(key) == expected
                and host.get("NetworkMode") == "none"
                and host.get("Privileged") is False
                and not host.get("PortBindings")
                and (name not in self.ids or self.ids[name] == info["Id"])
            )
        allowed = {self.name(n + suffix) for n in "ab" for suffix in ("", "-keeper", "-sync")}
        if name not in allowed:
            return False
        if name in self.ids:
            return self.ids[name] == info["Id"]
        if name.endswith("-sync"):
            owner = name[:-5]
            mode = info["HostConfig"].get("NetworkMode")
            return owner in self.ids and mode in ("container:" + owner, "container:" + self.ids[owner])
        networks = info["NetworkSettings"].get("Networks", {})
        return any(
            net in self.networks and data.get("NetworkID") == self.networks[net]
            for net, data in networks.items()
        )

    def identify(self, name):
        try:
            records = json.loads(self.docker("container", "inspect", name))
        except ValueError:
            records = None
        if not isinstance(records, list) or len(records) != 1 or not isinstance(records[0], dict):
            raise LabError("Could not inspect %s" % name)
        info = records[0]
        if info.get("Name") != "/" + name or not self.owns(info):
            raise LabError("Could not confirm ownership of %s" % name)
        self.ids[name] = info["Id"]

    def cleanup(self):
        failed = []
        if self.claimed:
            # A tool may have created only the first of two containers before failing.
            try:
                names = set(self.docker("container", "ls", "-a", "--format", "{{.Names}}").splitlines())
                for name in self.claimed:
                    if name in names and name not in self.ids:
                        try:
                            self.identify(name)
                        except LabError:
                            failed.append(name)
            except LabError:
                failed.append("listing containers")
        for name in reversed(self.claimed):
            if name in self.ids:
                try:
                    self.docker("rm", "-fv", self.ids[name])
                except LabError:
                    failed.append(name)
        for volume in sorted(self.volumes):
            try:
                self.check_volume(volume)
                self.docker("volume", "rm", volume)
            except LabError:
                failed.append(volume)
        for network, network_id in self.networks.items():
            try:
                self.docker("network", "rm", network_id)
            except LabError:
                failed.append(network)
        if failed:
            raise LabError(
                "Check Docker resources for %s. Cleanup incomplete for %s"
                % (self.prefix, ", ".join(failed))
            )
