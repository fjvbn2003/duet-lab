"""Read back one locally created artifact in a new networkless Docker sandbox."""

import base64
import re
import secrets
import time

from .arena import Arena, LabError, run
from .events import ETCD, QUERIES, VALKEY, columns, etcd_rows, filenames

FILE = "/tmp/duet.backup"


class Isolated:
    def __init__(self, root, engine, image):
        self.a = Arena(root, engine)
        self.image = image

    def __enter__(self):
        # Deliberately skip Arena.prepare(). No LAN or replication bridge is needed.
        return self

    def __exit__(self, *unused):
        self.a.cleanup()

    def create(self, *command, options=(), role="restore"):
        a = self.a
        name = a.name(role)
        a.claimed.append(name)
        cid = a.docker(
            "create",
            "--network",
            "none",
            "--name",
            name,
            "--label",
            a.label,
            "--security-opt=no-new-privileges",
            *options,
            self.image,
            *command,
        )
        a.identify(name)
        if cid != a.ids[name]:
            raise LabError("The isolated container identity changed before startup.")
        return cid

    def copy(self, cid, path, dest=FILE):
        self.a.docker("cp", str(path), f"{cid}:{dest}")

    def execute(self, cid, *command, options=(), stdin=None):
        return self.a.docker("exec", "-i", *options, cid, *command, stdin=stdin, timeout=120)

    def startup_state(self, cid, probe):
        # Request only these fields. Logs and the full config can contain credentials.
        message = "Cannot confirm the state of isolated " + self.a.engine + "."
        try:
            state = self.a.docker(
                "container",
                "inspect",
                "--format",
                "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}",
                cid,
                timeout=5,
            )
        except LabError:
            raise LabError(message) from None
        match = re.fullmatch(
            r"(running|exited|dead|paused|created|restarting|removing) ([0-9]{1,3}) (true|false)",
            state,
        )
        if not match:
            raise LabError(message)
        status, code, oom = match.groups()
        detail = f"container {status}, exit {code}, OOMKilled={oom}, probe exit {probe}"
        if status != "running" or oom == "true":
            raise LabError(f"Cannot start isolated {self.a.engine} ({detail}).")
        return detail

    def start(self, cid, *health, options=()):
        self.a.docker("start", cid)
        if not health:
            return

        # Poll less often on slow storage. Never retry a start or a restore.
        deadline = time.monotonic() + 120
        inspect_at = 0
        delay = 0.5
        count = 0
        last = None
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            result = run(
                ["docker", "exec", *options, cid, *health],
                env=self.a.env,
                cwd=self.a.root,
                accept=(0, 1, 2),
                timeout=min(12, left),
                purpose="restore readiness probe",
            )
            count += 1
            last = result.returncode
            now = time.monotonic()
            if now >= deadline:
                break
            if last == 0:
                return
            if now >= inspect_at:
                self.startup_state(cid, last)
                inspect_at = now + 5
            left = deadline - time.monotonic()
            if left > 0:
                time.sleep(min(delay, left))
                delay = min(2, delay * 2)

        detail = self.startup_state(cid, last)
        raise LabError(
            f"Timed out waiting for isolated {self.a.engine} to start "
            f"(120 seconds, {count} probes, {detail})."
        )

    def read(self, artifact):
        restore = {
            "postgres": self.postgres,
            "mariadb": self.mariadb,
            "valkey": self.valkey,
            "etcd": self.etcd,
            "clickhouse": self.clickhouse,
            "seaweedfs": self.seaweedfs,
        }
        return restore[self.a.engine](artifact.path)

    def postgres(self, path):
        self.a.env["POSTGRES_PASSWORD"] = secrets.token_hex(24)
        cid = self.create(options=("-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_DB=app"))
        self.copy(cid, path)
        self.start(cid, "pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "app")
        self.execute(
            cid,
            "pg_restore",
            "--exit-on-error",
            "--single-transaction",
            "--no-owner",
            "--no-privileges",
            "-U",
            "postgres",
            "-d",
            "app",
            FILE,
        )
        return columns(
            self.execute(
                cid,
                "psql",
                "-U",
                "postgres",
                "-d",
                "app",
                "-XqAt",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                QUERIES["postgres"],
            )
        )

    def mariadb(self, path):
        self.a.env["MARIADB_ROOT_PASSWORD"] = self.a.env["MYSQL_PWD"] = secrets.token_hex(24)
        cid = self.create(
            options=(
                "-e",
                "MARIADB_ROOT_PASSWORD",
            )
        )
        self.copy(cid, path)
        env = ("-e", "MYSQL_PWD")
        self.start(
            cid, "mariadb", "-uroot", "--protocol=tcp", "-h127.0.0.1", "-e", "SELECT 1", options=env
        )
        self.execute(cid, "sh", "-ec", "mariadb -uroot < /tmp/duet.backup", options=env)
        return columns(
            self.execute(cid, "mariadb", "-uroot", "-NB", "-e", QUERIES["mariadb"], options=env)
        )

    def valkey(self, path):
        cid = self.create(
            "valkey-server",
            "--bind",
            "127.0.0.1",
            "--dir",
            "/data",
            "--dbfilename",
            "dump.rdb",
            "--appendonly",
            "no",
            "--save",
            "",
        )
        self.copy(cid, path, "/data/dump.rdb")
        self.start(cid, "valkey-cli", "-e", "ping")
        return columns(self.execute(cid, "valkey-cli", "-e", *VALKEY))

    def clickhouse(self, path):
        cid = self.create("300", options=("--entrypoint", "sleep"))
        self.copy(cid, path)
        self.start(cid)
        query = (
            "CREATE TABLE events(id UInt64,value String) ENGINE=MergeTree ORDER BY id;"
            "INSERT INTO events FROM INFILE '/tmp/duet.backup' FORMAT Native;"
            "SELECT id, hex(value) FROM events ORDER BY id"
        )
        return columns(
            self.execute(
                cid,
                "clickhouse",
                "local",
                "--path",
                "/tmp/restore-db",
                "--max_threads=2",
                "--multiquery",
                "--query",
                query,
            )
        )

    def etcd(self, path):
        # etcdutl and etcd share a new, labelled volume. Neither uses the original cluster's data.
        volume = self.a.volume("restore")
        opts = ("--volume", volume + ":/restored")
        peer = "http://127.0.0.1:2380"
        client = "https://127.0.0.1:2379"
        original = self.a.root / "conf-a" / "mount"
        member = (
            "--data-dir",
            "/restored/data",
            "--name",
            "offline",
            "--initial-advertise-peer-urls",
            peer,
            "--initial-cluster",
            "offline=" + peer,
        )
        helper = self.create(
            "etcdutl", "snapshot", "restore", "/snapshot.db", *member, role="unpack", options=opts
        )
        self.copy(helper, path, "/snapshot.db")
        self.start(helper)
        if self.a.docker("wait", helper, timeout=120) != "0":
            raise LabError("etcdutl refused the snapshot.")
        cid = self.create(
            "etcd",
            *member,
            "--listen-peer-urls",
            peer,
            "--listen-client-urls",
            client,
            "--advertise-client-urls",
            client,
            "--cert-file",
            "/tls/node.crt",
            "--key-file",
            "/tls/node.key",
            "--trusted-ca-file",
            "/tls/ca.crt",
            "--client-cert-auth=true",
            options=opts,
        )
        self.copy(cid, original, "/tls")
        cli = (
            "etcdctl",
            "--command-timeout=4s",
            "--endpoints=" + client,
            "--cacert=/tls/ca.crt",
            "--cert=/tls/root.crt",
            "--key=/tls/root.key",
        )
        self.start(cid, *cli, "endpoint", "health")
        return etcd_rows(self.execute(cid, *cli, *ETCD))

    def seaweedfs(self, path):
        payloads = columns(path.read_text(encoding="ascii"))
        base = "http://127.0.0.1:8888"
        cid = self.create(
            "server",
            "-ip=127.0.0.1",
            "-ip.bind=127.0.0.1",
            "-dir=/data",
            "-filer",
            "-volume.max=30",
            "-master.volumeSizeLimitMB=64",
        )
        self.start(cid, "wget", "-q", "-T", "4", "-O", "/dev/null", base + "/")
        for i, value in payloads.items():
            body = (
                f'--duet\r\nContent-Disposition: form-data; name="file"; filename="{i}.txt"\r\n'
                "Content-Type: text/plain\r\n\r\n" + value.decode("ascii") + "\r\n--duet--\r\n"
            )
            self.execute(cid, "sh", "-ec", "cat >/tmp/body", stdin=body)
            self.execute(
                cid,
                "wget",
                "-q",
                "-T",
                "10",
                "-O",
                "-",
                "--header",
                "Content-Type: multipart/form-data; boundary=duet",
                "--post-file=/tmp/body",
                f"{base}/events/{i}.txt",
            )
        sizes = filenames(
            self.execute(
                cid,
                "wget",
                "-q",
                "-O",
                "-",
                "--header",
                "Accept: application/json",
                base + "/events/?limit=64",
            )
        )
        records = {}
        for i, size in sizes.items():
            self.execute(cid, "wget", "-q", "-O", "/tmp/value", f"{base}/events/{i}.txt")
            value = base64.b64decode(
                self.execute(cid, "base64", "/tmp/value").replace("\n", ""), validate=True
            )
            if len(value) != size:
                raise LabError("Incomplete file in the restored filer.")
            records[i] = value
        return records
