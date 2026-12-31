"""Measure one acknowledged write across a real break in the replication link."""

import http.client
import json
import secrets
import time
from datetime import datetime, timezone

from .arena import LabError, run
from .protocol import observe

PORTS = {"valkey": 6379, "mariadb": 3306, "clickhouse": 9000, "etcd": 2379, "seaweedfs": 8888}


class WaitTimeout(LabError):
    """A completed poll missed the deadline. Errors from the poll itself propagate separately."""


def until(fn, label, timeout=90):
    deadline = time.monotonic() + timeout
    while True:
        result = fn()
        if result:
            return result
        if time.monotonic() >= deadline:
            raise WaitTimeout("Timed out waiting for " + label)
        time.sleep(0.5)


def etcd_start_hint(result):
    # Never relay a path, certificate diagnostic or a log line from the child.
    for prefix, hint in (
        ("could not start the container:", "container launch unconfirmed"),
        ("could not prepare the new cluster:", "bootstrap failed"),
        ("could not join the peer's cluster:", "learner join failed"),
        ("the container stopped right after it started:", "member exited during startup"),
        ("unexpected cluster membership.", "unexpected membership"),
    ):
        if result.stderr.startswith("etcdduet: " + prefix):
            return ", " + hint
    if result.stdout.startswith("the learner was started but has not caught up after "):
        return ", learner catch-up unconfirmed"
    return ""


class Trial:
    def __init__(self, arena, binary, image):
        self.a = arena
        self.engine = arena.engine
        self.binary = binary
        self.image = image
        self.ports = {}
        self.cli = []

    def tool(self, command, *args, purpose=None, **kwargs):
        return run(
            [str(self.binary), command, *args],
            purpose=purpose or self.binary.name + " " + command,
            env=self.a.env,
            cwd=self.a.root,
            **kwargs,
        )

    def start(self):
        a = self.a
        if self.engine == "postgres":
            a.env["POSTGRES_PASSWORD"] = a.env["PGPASSWORD"] = secrets.token_hex(24)
        elif self.engine == "etcd":
            self.tool("secret", "--host", a.ip("a"), "--host", a.ip("b"), "--out", "secret")
        elif self.engine != "seaweedfs":
            path = a.root / "secret"
            path.write_text(self.tool("secret").stdout + "\n")
            path.chmod(0o600)

        for node, peer in (("a", "b"), ("b", "a")):
            name = a.name(node)
            resources = [name]
            if self.engine == "clickhouse":
                resources.append(name + "-keeper")
            if self.engine == "seaweedfs":
                resources.append(name + "-sync")
            a.claimed.extend(resources)
            if self.engine == "postgres":
                self.postgres(node)
            elif self.engine == "etcd":
                self.start_etcd(node, peer)
            else:
                self.tool("up", *self.up_args(node, peer), timeout=240)
            for container in resources:
                a.identify(container)
        self.initialize()

    def start_etcd(self, node, peer):
        if node == "a":
            # The tool normally removes this helper before starting the lead.
            self.a.claimed.append(self.a.name("a-init"))
            self.a.etcd_bootstrap_image = self.image
        label = "etcdduet up on " + node.upper()
        result = self.tool(
            "up", *self.up_args(node, peer), purpose=label, timeout=240, accept=(0, 1, 2)
        )
        if result.returncode:
            raise LabError(f"{label} failed (exit {result.returncode}{etcd_start_hint(result)})")

    def up_args(self, node, peer):
        a = self.a
        lead = node == "a"
        conf = str(a.root / ("conf-" + node))
        args = [
            "--runtime",
            "docker",
            "--name",
            a.name(node),
            "--image",
            self.image,
            "--network",
            a.lan(node),
            "--data",
            a.volume(node),
        ]
        if self.engine == "seaweedfs":
            self.ports[node] = a.port()
        # Empty host port lets Docker allocate the binding atomically.
        args += ["--publish", "127.0.0.1:%s:%d" % (self.ports.get(node, ""), PORTS[self.engine])]
        link = "name=%s,ip=%s" % (a.link, a.ip(node))
        if self.engine != "clickhouse":
            args += ["--network", link]
        if self.engine == "seaweedfs":
            return args + [
                "--node-id",
                node,
                "--peer",
                a.name(peer),
                "--tick-seconds",
                "1",
                "--volume-max",
                "30",
                "--volume-size-limit-mb",
                "64",
            ]
        args += ["--secret-file", str(a.root / "secret"), "--conf", conf]
        if self.engine == "mariadb":
            return (
                args
                + ["--node-id", "1" if lead else "2", "--peer", a.name(peer)]
                + (["--first"] if lead else [])
            )
        if self.engine == "valkey":
            return args + [
                "--role",
                "primary" if lead else "replica",
                "--peer",
                a.ip(peer),
                "--announce",
                a.ip(node),
            ]
        args += ["--role", "lead" if lead else "follow"]
        if self.engine == "etcd":
            return args + ["--advertise", a.ip(node), "--peer", a.ip(peer)]
        return args + [
            "--node-id",
            "1" if lead else "2",
            "--advertise",
            a.name(node),
            "--keeper-data",
            a.volume(node + "-keeper"),
            "--advertise-keeper",
            a.name(node + "-keeper"),
            "--peer",
            a.name(peer),
            "--peer-keeper",
            a.name(peer + "-keeper"),
            "--keeper-port",
            a.port(),
            "--raft-bind",
            "none",
            "--low-memory",
            "--server-run-arg=--network=" + link,
            "--keeper-run-arg=--network=name=%s,ip=%s" % (a.link, a.ip(node + "-keeper")),
            "--run-arg=--add-host=%s:%s" % (a.name(peer), a.ip(peer)),
            "--run-arg=--add-host=%s:%s" % (a.name(peer + "-keeper"), a.ip(peer + "-keeper")),
        ]

    def postgres(self, node):
        a = self.a
        # Only in these containers. A SYN sent during the cut can otherwise
        # outlive the entire trial, even with a libpq connect_timeout.
        a.docker(
            "run",
            "-d",
            "--sysctl",
            "net.ipv4.tcp_syn_retries=2",
            "--name",
            a.name(node),
            "--network",
            a.lan(node),
            "--network",
            "name=%s,ip=%s" % (a.link, a.ip(node)),
            "-e",
            "POSTGRES_PASSWORD",
            "-e",
            "POSTGRES_DB=app",
            self.image,
            "-c",
            "wal_level=logical",
            "-c",
            "max_slot_wal_keep_size=1GB",
            "-c",
            "wal_retrieve_retry_interval=1s",
            "-c",
            "wal_sender_timeout=5s",
            "-c",
            "wal_receiver_timeout=5s",
        )
        admin = json.loads(a.docker("inspect", a.name(node)))[0]["NetworkSettings"]["Networks"][
            a.lan(node)
        ]
        prefix = "PGDUET_" + node.upper()
        a.env[prefix + "_DSN"] = "dbname=app user=postgres host=" + admin["IPAddress"]
        a.env[prefix + "_PEER_DSN"] = "dbname=app user=postgres host=%s password=%s" % (
            a.ip(node),
            a.env["PGPASSWORD"],
        )

    def initialize(self):
        a = self.a
        if self.engine == "postgres":

            def ready():
                return all(
                    run(
                        [
                            "docker",
                            "exec",
                            a.name(n),
                            "pg_isready",
                            "-h",
                            "127.0.0.1",
                            "-U",
                            "postgres",
                            "-d",
                            "app",
                        ],
                        env=a.env,
                        timeout=5,
                        accept=(0, 1, 2),
                    ).returncode
                    == 0
                    for n in "ab"
                )

            until(ready, "PostgreSQL to accept TCP connections")
            for client in ("psql", "pg_dump"):
                a.env["PGDUET_" + client.upper()] = (
                    "docker exec -i -e PGPASSWORD -e PGCONNECT_TIMEOUT %s %s" % (a.name("a"), client)
                )
            self.query("a", "CREATE TABLE events(id integer PRIMARY KEY, value text NOT NULL)")
            self.tool("init", "--tables", "events", "--copy-schema", timeout=150)
        elif self.engine == "seaweedfs":
            self.cli = [
                "--a",
                "http://127.0.0.1:" + self.ports["a"],
                "--b",
                "http://127.0.0.1:" + self.ports["b"],
            ]
        else:
            self.cli = ["--name", a.name("a")]
            if self.engine in ("clickhouse", "etcd"):
                self.cli += ["--conf", str(a.root / "conf-a")]
            if self.engine != "clickhouse":
                self.cli += ["--runtime", "docker"]
            if self.engine == "mariadb":
                self.query(
                    "a",
                    "CREATE DATABASE app; CREATE TABLE app.events(id int PRIMARY KEY, value varchar(8))",
                )
            if self.engine == "clickhouse":
                self.query("a", "CREATE DATABASE app ON CLUSTER duet")
                self.query(
                    "a",
                    "CREATE TABLE app.events ON CLUSTER duet (id UInt64, value String) "
                    "ENGINE = ReplicatedMergeTree ORDER BY id",
                )

    def query(self, node, *command):
        client = {
            "postgres": ["psql", "-U", "postgres", "-d", "app", "-XqAt", "-v", "ON_ERROR_STOP=1", "-c"],
            "mariadb": ["mariadb", "--defaults-extra-file=/etc/mariaduet/local.cnf", "-NB", "-e"],
            "clickhouse": [
                "clickhouse-client",
                "--config-file",
                "/etc/clickduet/client.xml",
                "--async_insert",
                "0",
                "-q",
            ],
            "etcd": ["etcdctl", "--command-timeout=5s"],
            "valkey": ["sh", "/etc/valkeyduet/cli.sh", "local"],
        }[self.engine]
        return self.a.docker("exec", self.a.name(node), *client, *command, timeout=60)

    def filer(self, node, value=None, *, filename="latest.txt"):
        conn = http.client.HTTPConnection("127.0.0.1", self.ports[node], timeout=10)
        try:
            if value is None:
                conn.request("GET", "/events/" + filename)
            else:
                body = (
                    f'--lab\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                    "Content-Type: text/plain\r\n\r\n" + value + "\r\n--lab--\r\n"
                )
                conn.request(
                    "POST",
                    "/events/" + filename,
                    body,
                    {"Content-Type": "multipart/form-data; boundary=lab"},
                )
            response = conn.getresponse()
            data = response.read(4096)
            if value is None and response.status == 404:
                return ""
            if response.status not in (200, 201):
                raise LabError("Unexpected filer HTTP status %d" % response.status)
            return data.decode()
        finally:
            conn.close()

    def write(self, value):
        if self.engine == "seaweedfs":
            self.filer("a", value)
        elif self.engine in ("valkey", "etcd"):
            op = "SET" if self.engine == "valkey" else "put"
            if self.query("a", op, "latest", value) != "OK":
                raise LabError("Write was not acknowledged")
        else:
            table = "events" if self.engine == "postgres" else "app.events"
            self.query("a", "INSERT INTO %s VALUES (%d, '%s')" % (table, int(value[1]), value))

    def read(self):
        def read_node(node):
            if self.engine == "seaweedfs":
                return self.filer(node)
            if self.engine == "valkey":
                return self.query(node, "GET", "latest")
            if self.engine == "etcd":
                return self.query(node, "get", "--consistency=s", "--print-value-only", "latest")
            table = "events" if self.engine == "postgres" else "app.events"
            return self.query(node, "SELECT value FROM %s ORDER BY id DESC LIMIT 1" % table)

        return read_node("a"), read_node("b")

    def probe(self):
        extra = ["--max-age-seconds", "4"] if self.engine == "seaweedfs" else []
        p = self.tool("check", *self.cli, "--json", "--timeout", "3", *extra, accept=(0, 1), timeout=22)
        return observe(self.binary.name, p.returncode, p.stdout)

    def cut(self):
        for node in self.link_endpoints():
            self.a.docker("network", "disconnect", self.a.link, self.a.ids[self.a.name(node)])

    def heal(self):
        for node in reversed(self.link_endpoints()):
            self.a.docker(
                "network", "connect", "--ip", self.a.ip(node), self.a.link, self.a.ids[self.a.name(node)]
            )

    def link_endpoints(self):
        return {"clickhouse": ("b", "b-keeper"), "seaweedfs": ("b",), "mariadb": ("b",)}.get(
            self.engine, ("a", "b")
        )

    def verify(self):
        self.tool("verify", *self.cli, "--wait", "60", timeout=100)

    def exercise(self):
        started = time.monotonic()
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        steps = []

        def sample(phase, expected, healthy):
            def check():
                report = self.probe()
                if report["healthy"] != healthy:
                    return None
                values = self.read()
                if values != expected:
                    return None
                return {
                    "phase": phase,
                    "elapsed_ms": round((time.monotonic() - started) * 1000),
                    "a": values[0],
                    "b": values[1],
                    "check": report,
                }

            event = until(check, "%s, A=%s B=%s" % (phase, *expected))
            print(
                "  %-12s A=%s  B=%s    %s"
                % (phase, *expected, "healthy" if healthy else ", ".join(event["check"]["reasons"])),
                flush=True,
            )
            steps.append(event)

        self.write("v1")
        sample("connected", ("v1", "v1"), True)
        self.cut()
        self.write("v2")
        sample("partitioned", ("v2", "v1"), False)
        self.heal()
        sample("reconnected", ("v2", "v2"), True)
        self.verify()
        return {
            "observed_at": timestamp,
            "steps": steps,
            "verified": True,
            "duration_ms": round((time.monotonic() - started) * 1000),
        }
