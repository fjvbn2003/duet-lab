"""Replay the eight observations on a disposable local PostgreSQL pair."""
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

from rehearse import HERE, LOOPBACK, Exercise, require, wait

# Only these files from fjvbn2003/pgduet@7c43941ca9c91937f35e6e56a7ef3ead306cbf7b
# enter the scratch directory. Do not pick up a local pgduet.conf or its DSNs.
REVISION = "7c43941ca9c91937f35e6e56a7ef3ead306cbf7b"
PINNED = {
    "bin/pgduet": "7ce84c87ff8ab8b910a2c2ec1729cc55e31e2a0ac8b23033f162c4b6acfeed69",
    "lib/serve.py": "120012270435c855321389bc08c58f158d5894cc7dbe6d4adb497df228f57a49",
    "sql/pgduet.sql": "eb9f9a2ee9c37203776c5f6e57d8443bfe5b10d4c29b6003025885cfbc4cba08",
}
APP_RIGHTS = "INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public"
TRIALS = 35
# Official multi-architecture indexes for PostgreSQL 16.16 and 19.0.
INDEX = {
    16: "8c56a5f8982cf54400049fdfa1887ac6c3894f9a3c2e1c96646a69a7b9751084",
    19: "a3b48114862b375a73475637947e96ac529f8833eb805f85e9b3c7257e5f03e8",
}


def image_name(major, local_tag=False):
    if major not in INDEX:
        raise ValueError("Choose PostgreSQL 16 or 19")
    return f"postgres:{major}" if local_tag else "postgres@sha256:" + INDEX[major]


def save_report(path, record):
    body = json.dumps(record, indent=2, sort_keys=True) + "\n"
    with open(path, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as dest:
        dest.write(body)


def stage(src, root):
    files = {}
    for name, digest in PINNED.items():
        path = src / name
        if (path.is_symlink() or path.parent.is_symlink() or not path.is_file()
                or path.stat().st_size > 2_000_000):
            raise ValueError("Expected a regular pgduet source file: " + name)
        files[name] = path.read_bytes()
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise ValueError(f"Unexpected pgduet file {name}. Use the revision in the guide.")
    for name, contents in files.items():
        path = root / name
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as out:
            out.write(contents)
    (root / "bin/pgduet").chmod(0o700)
    shutil.copyfile(HERE / "approval.lua", root / "approval.lua")


def local_port(address):
    match = re.fullmatch(r"127\.0\.0\.1:([0-9]{4,5})", address)
    if not match or not 1024 <= int(match[1]) <= 65535:
        raise ValueError("Expected one unprivileged IPv4 loopback port")
    return int(match[1])


def scratch_ids(output):
    ids = output.splitlines()
    if any(not re.fullmatch("[a-f0-9]{64}", item) for item in ids):
        raise ValueError("Unexpected Docker ID during cleanup")
    return ids


def was_closed(message):
    return any(text in message for text in ("server closed the connection unexpectedly", "Connection reset by peer"))


def local_environment():
    if os.environ.get("DOCKER_HOST") or os.environ.get("DOCKER_CONTEXT"):
        raise ValueError("Use the local Docker context without DOCKER_HOST or DOCKER_CONTEXT overrides")
    endpoint = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"], text=True, timeout=10,
    ).strip()
    if not endpoint.startswith("unix:///") or not stat.S_ISSOCK(os.stat(endpoint[7:]).st_mode):
        raise ValueError("This exercise requires Docker on a local Unix socket")
    return {
        "PATH": os.environ["PATH"], "HOME": str(Path.home()), "LC_ALL": "C",
        "DOCKER_HOST": endpoint, "PGCONNECT_TIMEOUT": "3", "PYTHONDONTWRITEBYTECODE": "1",
    }


def choose_ports():
    # Ask the kernel for four distinct ports, then publish the two data
    # ports explicitly. Docker can reassign an implicit port on restart.
    with ExitStack() as stack:
        ports = []
        for _ in range(2):
            pair = {}
            for node in "AB":
                stream = stack.enter_context(socket.socket())
                stream.bind((LOOPBACK, 0))
                pair[node] = stream.getsockname()[1]
            ports.append(pair)
    return ports


@contextmanager
def service(command, cwd, env):
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as child:
        try:
            yield child
        finally:
            child.terminate()
            try:
                child.wait(timeout=8)
            except subprocess.TimeoutExpired:
                child.kill()
                raise


class Pair:
    def __init__(self, root, driver, major):
        self.root = root
        self.driver = driver
        self.major = major
        self.env = local_environment()
        self.suffix = secrets.token_hex(12)
        self.network = "duet-drill-" + self.suffix
        self.label = "io.github.fjvbn2003.duet-lab.route=" + self.suffix
        self.nodes = {n: self.network + "-" + n.lower() for n in "AB"}
        self.probes, self.data = choose_ports()
        self.admin, self.probe, self.app = (secrets.token_hex(24) for _ in range(3))
        self.tool = [str(root / "bin/pgduet"), "--config", os.devnull]
        self.results = {"closed": [], "states": [], "writers": [], "direct_rejections": [], "direct_rollbacks": []}

    def execute(self, command, stdin=None, env=None, timeout=90):
        result = subprocess.run(command, cwd=self.root, env=env or self.env, input=stdin or "",
                                capture_output=True, text=True, timeout=timeout, check=False)
        if result.returncode:
            # Never include a connection string, database reply or secret in errors.
            raise RuntimeError(f"{Path(command[0]).name} {command[1]} exited {result.returncode}")
        return result.stdout.strip()

    def docker(self, *args, **options):
        return self.execute(["docker", *args], **options)

    def clean(self):
        for kind in ("container", "network"):
            flags = ["--all"] if kind == "container" else []
            query = [kind, "ls", *flags, "--quiet", "--no-trunc", "--filter", "label=" + self.label]
            ids = scratch_ids(self.docker(*query))
            if ids:
                options = ["--force", "--volumes"] if kind == "container" else []
                self.docker(kind, "rm", *options, *ids)
                require(not self.docker(*query), f"Check {self.label} for remaining objects")

    def check_port(self, node):
        actual = local_port(self.docker("port", self.nodes[node], "5432/tcp"))
        require(actual == self.data[node], f"Docker changed the published port for {node}")

    def sql(self, node, sql):
        return self.docker("exec", "-i", self.nodes[node], "psql", "-XqAt", "-v", "ON_ERROR_STOP=1",
                           "-U", "postgres", "-d", "app", stdin=sql, timeout=12)

    def ready(self, node):
        try:
            # The image uses a socket-only server while running init scripts.
            return self.sql(node, "SELECT current_setting('listen_addresses') <> '';") == "t"
        except (RuntimeError, subprocess.TimeoutExpired):
            return False

    def pg(self, *args):
        return self.execute(self.tool + list(args), timeout=150)

    def create(self, local_tag=False, *, prepared=False):
        # Look up a local image once. Use its immutable ID even if the tag moves mid-run.
        name = image_name(self.major, local_tag)
        try:
            image = self.docker("image", "inspect", "--format", "{{.Id}}", name)
        except RuntimeError:
            raise RuntimeError(f"Cannot inspect local image {name}. Follow the image step in the guide.") from None
        require(re.fullmatch("sha256:[0-9a-f]{64}", image), "No such local PostgreSQL image")
        self.docker("network", "create", "--label", self.label, self.network)
        for node, name in self.nodes.items():
            self.docker(
                "run", "-d", "--pull=never", "--name", name, "--network", self.network,
                "--memory", "512m", "--label", self.label, "-p", f"{LOOPBACK}:{self.data[node]}:5432",
                "-e", "POSTGRES_DB=app", "-e", "POSTGRES_PASSWORD", image,
                "-c", "wal_level=logical", "-c", "max_slot_wal_keep_size=1GB",
                "-c", "wal_retrieve_retry_interval=1s", "-c", "wal_receiver_timeout=10s",
                "-c", "wal_sender_timeout=10s", "-c", f"cluster_name={node}",
                *(("-c", "max_prepared_transactions=2") if prepared else ()),
                "-c", "max_connections=40", "-c", "reserved_connections=3",
                env=dict(self.env, POSTGRES_PASSWORD=self.admin),
            )
            self.check_port(node)
            self.env[f"PGDUET_{node}_DSN"] = f"host={name} dbname=app user=postgres"
            self.env[f"PGDUET_{node}_PEER_DSN"] = self.env[f"PGDUET_{node}_DSN"] + " password=" + self.admin
        # Reuse the matching PostgreSQL tools on B. There is no third container.
        clients = f"docker exec -i -e PGPASSWORD -e PGCONNECT_TIMEOUT {self.nodes['B']}"
        self.env.update(PGPASSWORD=self.admin, PGDUET_PSQL=clients + " timeout -k 1 60 psql",
                        PGDUET_PG_DUMP=clients + " pg_dump")
        versions = []
        for node in self.nodes:
            wait(lambda node=node: self.ready(node), f"PostgreSQL {node} failed to start", timeout=70)
            version = self.sql(node, "SHOW server_version;").split()[0]
            require(version.startswith(f"{self.major}."), "The server version differs from its tag")
            versions.append(version)
            self.sql(node, f"""
                CREATE ROLE app LOGIN PASSWORD '{self.app}';
                CREATE ROLE probe LOGIN PASSWORD '{self.probe}';
                GRANT pg_use_reserved_connections TO probe;
            """)
        require(versions[0] == versions[1], "Different server versions")
        self.image = image
        self.results["version"] = versions[0]
        print(f"PostgreSQL {versions[0]} · A + B · {image}", flush=True)
        self.sql("A", """
            CREATE TABLE customers (id int PRIMARY KEY);
            CREATE TABLE orders (id int PRIMARY KEY, buyer int NOT NULL REFERENCES customers(id));
            CREATE TABLE moves (id int PRIMARY KEY);
            INSERT INTO customers VALUES (7);
            INSERT INTO orders VALUES (1, 7);
        """)
        self.pg("init", "--all", "--copy-schema", "--sync-timeout", "75")
        for node in self.nodes:
            self.sql(node, """
                GRANT SELECT ON ALL TABLES IN SCHEMA public TO app;
                GRANT USAGE ON SCHEMA pgduet TO probe;
                GRANT SELECT ON pgduet.node, pgduet.managed TO probe;
            """)
        self.sql("A", f"GRANT {APP_RIGHTS} TO app;")
        self.pg("wait", "--timeout", "60")
        self.pg("check", "--app-role", "app", "--writer", "a")
        self.verify("1")

    def watch(self, stack):
        env = {k: v for k, v in self.env.items() if "_PEER_DSN" not in k}
        env["PGPASSWORD"] = self.probe
        for node, name in self.nodes.items():
            env[f"PGDUET_{node}_DSN"] = f"host={name} dbname=app user=probe"
        for node, port in self.probes.items():
            cmd = self.tool + ["serve", "--node", node.lower(), "--listen", f"{LOOPBACK}:{port}", "--app-role", "app"]
            stack.enter_context(service(cmd, self.root, env))

    def verify(self, expected):
        self.pg("verify", "--wait", "60", "--fk")
        self.results["foreign_keys_ok"] = True
        for node in self.nodes:
            actual = self.sql(node, "SELECT string_agg(id::text, ',' ORDER BY id) FROM orders;")
            moves = self.sql(node, "SELECT count(*) FROM moves;")
            require(actual == expected and moves == "0", f"Unexpected orders or test rows on {node}")
            self.results["orders_" + node.lower()] = [int(n) for n in actual.split(",")]
            self.results["moves_" + node.lower()] = int(moves)

    def connect(self, port):
        return self.driver.connect(
            host=LOOPBACK, hostaddr=LOOPBACK, port=port, dbname="app", user="app",
            password=self.app, connect_timeout=4, autocommit=True, sslmode="disable",
            gssencmode="disable", options="-c statement_timeout=4000",
        )

    def direct_rollback(self, node):
        with self.connect(self.data[node]) as db:
            db.execute("BEGIN")
            db.execute("INSERT INTO moves VALUES (-2)")
            db.execute("ROLLBACK")
        self.results["direct_rollbacks"].append(node)
        print(f"   {node} · direct INSERT + ROLLBACK", flush=True)

    def no_grant(self, node):
        with self.connect(self.data[node]) as db:
            try:
                db.execute("INSERT INTO moves VALUES (-1)")
            except self.driver.errors.InsufficientPrivilege as error:
                require(error.sqlstate == "42501", "Expected an INSERT privilege error")
                self.results["direct_rejections"].append(error.sqlstate)
                return
        raise RuntimeError(f"Direct write succeeded on {node}")

    def record_route(self, proxy, state):
        observed = proxy.command("status").split()
        require(observed[:3] == [state, "pgduet", proxy.node], "Unexpected route in the test record")
        self.results["states"].append(observed[0])

    def blocked(self, proxy, health, first):
        proxy.expect("HELD", health, timeout=80)
        closed = 0
        for n in range(first, first + TRIALS):
            try:
                db = self.connect(proxy.front[1])
            except self.driver.OperationalError as error:
                if error.sqlstate or not was_closed(str(error)):
                    raise RuntimeError("Expected a closed connection, got a different error") from None
                closed += 1
            else:
                with db:
                    db.execute("INSERT INTO moves VALUES (%s)", (n,))
                raise RuntimeError("Unexpected write through the closed route")
            time.sleep(0.08)
        proxy.expect("HELD", health)
        self.record_route(proxy, "HELD")
        self.results["closed"].append(closed)
        print(f"   {proxy.node} · HELD · {health} · {closed}/{TRIALS} closed", flush=True)

    def order(self, proxy, number):
        proxy.approve()
        with self.connect(proxy.front[1]) as db:
            row = db.execute(
                "INSERT INTO orders VALUES (%s, 7) RETURNING current_setting('cluster_name')", (number,),
            ).fetchone()
            require(row == (proxy.node,), "The receipt names the wrong node")
        self.record_route(proxy, "OPEN")
        self.results["writers"].append(row[0])
        print(f"   {proxy.node} · OPEN · order {number}", flush=True)

    def route(self, node):
        return Exercise(self.root, "pgduet", node, self.probes, self.data[node])

    def replay(self, lang):
        def step(number, en, ko):
            print(f"{number:02}  " + (ko if lang == "ko" else en), flush=True)

        with ExitStack() as stack:
            self.watch(stack)
            a = self.route("A")
            with a.run():
                step(1, "Start with order 1 on both nodes", "양쪽에서 주문 1번 확인")
                self.blocked(a, "healthy", 101)
                step(2, "Open A and confirm order 2", "A 승인 후 주문 2번 저장")
                self.order(a, 2)
                self.verify("1,2")
                self.no_grant("B")
                step(3, "Stop A and check B directly", "A를 멈추고 B에 직접 쓰기 시도")
                self.docker("stop", "-t", "15", self.nodes["A"])
                a.expect("HELD", "unavailable", timeout=45)
                self.no_grant("B")
                self.blocked(a, "unavailable", 201)
                step(4, "Restart A without opening the route", "A가 돌아와도 경로는 닫힌 채로 유지")
                self.docker("start", self.nodes["A"])
                self.check_port("A")
                wait(lambda: self.ready("A"), "A did not restart", timeout=60)
                self.pg("wait", "--timeout", "60")
                self.blocked(a, "healthy", 301)
                self.direct_rollback("A")
                step(5, "Hold A, compare copies and move the grant to B", "A를 다시 열고 닫은 뒤 대조하고 권한 이동")
                a.approve()
                require(a.command("hold") == "HELD", "Could not close A")
                self.sql("A", f"REVOKE {APP_RIGHTS} FROM app;")
                self.pg("check", "--app-role", "app", "--writer", "none")
                self.no_grant("A")
                self.no_grant("B")
                self.verify("1,2")
                a.expect("HELD", "unavailable", timeout=45)
                self.sql("B", f"GRANT {APP_RIGHTS} TO app;")
                self.pg("check", "--app-role", "app", "--writer", "b")
                self.no_grant("A")
                self.blocked(a, "unavailable", 401)
            b = self.route("B")
            with b.run():
                step(6, "Start the new proxy for B", "B를 지정한 프록시 시작")
                self.blocked(b, "healthy", 501)
                self.direct_rollback("B")
                step(7, "Open B and confirm order 3", "B 승인 후 주문 3번 저장")
                self.order(b, 3)
                step(8, "Close B and compare orders", "B를 닫고 두 서버의 주문 번호 대조")
                require(b.command("hold") == "HELD", "Could not close B")
                self.sql("B", f"REVOKE {APP_RIGHTS} FROM app;")
                self.pg("check", "--app-role", "app", "--writer", "none")
                self.verify("1,2,3")
                self.record_route(b, "HELD")
                print("   A = B · orders [1, 2, 3] · moves 0 · FK OK", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--pgduet", type=Path, required=True, help="local checkout of the revision in the guide")
    cli.add_argument("--major", type=int, choices=(16, 19), required=True, help="PostgreSQL major version")
    cli.add_argument("--local-tag", action="store_true",
                     help="use the local postgres:16 or postgres:19 tag instead of the pinned image")
    cli.add_argument("--lang", choices=("en", "ko"), default="en")
    cli.add_argument("--report", type=Path, help="write observations to a new private JSON file after cleanup")
    args = cli.parse_args()
    if args.report and (args.report.is_symlink() or args.report.exists() or not args.report.parent.is_dir()):
        cli.error("choose a new report file in an existing directory")
    # Keep inherited libpq service files and client options out of this process.
    for key in list(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    import psycopg
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="duet-orders-") as tmp:
        root = Path(tmp)
        stage(args.pgduet, root)
        version = subprocess.check_output(["haproxy", "-vv"], text=True, timeout=10)
        haproxy = re.search(r"HAProxy version ([0-9]+\.[0-9]+\.[0-9]+)", version)
        lua = re.search(r"Built with Lua version\s*:\s*Lua ([0-9]+\.[0-9]+\.[0-9]+)", version)
        require(haproxy and lua, "Expected HAProxy built with Lua. Check haproxy -vv.")
        pair = Pair(root, psycopg, args.major)
        print("Scratch label", pair.label, flush=True)
        try:
            pair.create(args.local_tag)
            pair.replay(args.lang)
        except psycopg.Error as error:
            raise RuntimeError(f"PostgreSQL client error ({error.sqlstate or type(error).__name__})") from None
        finally:
            pair.clean()
        if args.report:
            names = ["config.py", "approval.lua", "postgres.py", "rehearse.py"]
            save_report(args.report, {
                "pgduet": REVISION, "image_id": pair.image,
                "haproxy": haproxy[1], "lua": lua[1], "driver": psycopg.__version__,
                "sources": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in names},
                "result": pair.results,
            })
        print("PASS · cleaned", flush=True)


if __name__ == "__main__":
    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped: {error}")
