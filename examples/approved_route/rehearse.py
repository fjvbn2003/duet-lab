"""Run the example with a local HAProxy, two loopback probes and a one-byte echo service."""
import argparse
import csv
import shutil
import socket
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack, contextmanager, suppress
from pathlib import Path

from config import TOOLS, health_body, render

HERE = Path(__file__).resolve().parent
LOOPBACK = "127.0.0.1"
EXAMPLE = {"A": "192.0.2.11", "B": "192.0.2.12"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def wait(test, message, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if test():
            return
        time.sleep(0.05)
    raise TimeoutError(message)


class Probe(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(3)
        request = self.rfile.readline(1024).split()
        if len(request) < 2:
            return
        while self.rfile.readline(2048).strip():
            pass
        path = request[1].decode("ascii")
        if self.server.pause.is_set():
            self.server.started.set()
            self.server.resume.wait(1)
        status = self.server.answers.get(path, 404)
        content = health_body(self.server.tool, status) if status in (200, 503) else "unknown"
        if self.server.denied.is_set():
            status, content = 503, "no: local_unavailable"
        elif path == self.server.role:
            if self.server.bad_text.is_set():
                content = "x" * len(content)  # Same status and length, different reason.
            if self.server.wrong_role.is_set():
                status, content = (200, "yes") if status == 503 else (503, "no: wrong_role")
        body = (content + "\n").encode("ascii")
        headers = f"HTTP/1.0 {status} Test\r\nContent-Length: {len(body)}\r\n\r\n"
        with suppress(ConnectionError):
            self.wfile.write(headers.encode("ascii") + body)


class Echo(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(30)
        with suppress(ConnectionError, TimeoutError, socket.timeout):
            while self.request.recv(1):
                self.request.sendall(self.server.node.encode("ascii"))


def listen(stack, tool, node, rules=None):
    handler = Echo if rules is None else Probe
    server = stack.enter_context(socketserver.ThreadingTCPServer((LOOPBACK, 0), handler))
    server.tool, server.node = tool, node
    server.role = rules[-1][0] if rules else None
    server.bad_text = threading.Event()
    server.wrong_role = threading.Event()
    server.denied = threading.Event()
    server.pause = threading.Event()
    server.started = threading.Event()
    server.resume = threading.Event()
    server.answers = dict(rules or ())
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    stack.callback(server.shutdown)
    return server


def receive(stream):
    try:
        return stream.recv(1)
    except ConnectionResetError:
        return b""


class Exercise:
    def __init__(self, directory, tool, selected, probes, data):
        profile = TOOLS[tool]
        self.tool, self.node = tool, selected
        self.other = "B" if selected == "A" else "A"
        self.socket = directory / f"{tool}-{selected}.sock"
        self.file = directory / f"{tool}-{selected}.cfg"
        self.address = f"{LOOPBACK}:{data}"
        for port in (data, *probes.values()):
            require(type(port) is int and 1024 <= port <= 65535, "expected a local, unprivileged port")
        with socket.socket() as listener:
            listener.bind((LOOPBACK, 0))
            self.front = listener.getsockname()
        config = render(tool, selected, EXAMPLE["A"], EXAMPLE["B"])
        config = config.replace("/etc/duet-route/approval.lua", str(directory / "approval.lua"))
        config = config.replace(f"/run/duet-route/{tool}.sock", str(self.socket))
        config = config.replace(f"{LOOPBACK}:{profile.listen}", f"{LOOPBACK}:{self.front[1]}")
        config = config.replace(f"{EXAMPLE[selected]}:{profile.data}", self.address)
        config = config.replace(
            f"addr {EXAMPLE[self.other]} port {profile.probe}",
            f"addr {LOOPBACK} port {probes[self.other]}",
        ).replace(f"connect port {profile.probe}", f"connect port {probes[selected]}")
        require("192.0.2." not in config, "unmapped address in exercise")
        self.file.write_text(config, encoding="utf-8")

    @contextmanager
    def run(self):
        self.socket.unlink(missing_ok=True)
        flags = ["haproxy", "-dW", "-f", self.file]
        subprocess.run(flags + ["-c"], check=True)
        with tempfile.TemporaryFile() as log, subprocess.Popen(
            flags + ["-db"], stdin=subprocess.DEVNULL, stderr=log,
        ) as proxy:
            try:
                wait(lambda: proxy.poll() is not None or self.socket.exists(), "no admin socket")
                require(proxy.poll() is None, "HAProxy stopped unexpectedly")
                require(stat.S_IMODE(self.socket.stat().st_mode) == 0o600, "unexpected socket permissions")
                yield
                require(proxy.poll() is None, "HAProxy exited early")
                log.seek(0)
                for line in log:
                    if b"lua" in line.lower() and b"error" in line.lower():
                        raise RuntimeError("HAProxy reported a Lua error during the exercise")
            finally:
                proxy.terminate()
                try:
                    proxy.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proxy.kill()
                    raise

    def raw(self, line):
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(str(self.socket))
            client.sendall(f"{line}\n".encode("ascii"))
            client.shutdown(socket.SHUT_WR)
            with client.makefile("r", encoding="ascii") as message:
                return message.read().strip()

    def command(self, verb):
        return self.raw("duet " + verb)

    def checked(self, status):
        # Read the native counters. Calling 'duet status' here would run
        # inspect() and could mask a missed failure while there are no clients.
        rows = csv.DictReader(self.raw("show stat").lstrip("# ").splitlines())
        return any(row["pxname"] == self.tool and row["svname"] == self.node
                   and row["status"] == status for row in rows)

    def expect(self, state, health, timeout=12):
        expected = f"{state} {self.tool} {self.node} {self.address} {health}"
        wait(lambda: self.command("status") == expected, "expected " + expected, timeout)

    def review(self):
        reply = self.command("review").split()
        require(len(reply) == 5 and reply[:4] == ["REVIEW", self.tool, self.node, self.address], "bad review")
        return reply[-1]

    def approve(self):
        result = self.command(f"approve {self.tool} {self.node} {self.review()}")
        require(result == f"OPEN {self.tool} {self.node}", "approval failed")

    def denied(self):
        with socket.create_connection(self.front, timeout=3) as client:
            with suppress(ConnectionResetError, BrokenPipeError):
                client.sendall(b"?")
            require(not receive(client), "a held connection reached the data service")

    @contextmanager
    def session(self):
        with socket.create_connection(self.front, timeout=5) as client:
            client.sendall(b"?")
            require(receive(client) == self.node.encode("ascii"), "wrong destination")
            yield client


def exercise(tool, selected, expiry=False, lang="en"):
    def report(en, ko):
        print(ko if lang == "ko" else en, flush=True)

    report(f"{tool} · {selected} · loopback only", f"{tool} · {selected} · 로컬 모의 실습")
    profile = TOOLS[tool]
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="duet-route-", dir="/tmp")))
        shutil.copyfile(HERE / "approval.lua", root / "approval.lua")
        data = listen(stack, tool, selected)
        probes = {
            node: listen(stack, tool, node, profile.selected if node == selected else profile.peer)
            for node in EXAMPLE
        }
        ports = {n: p.server_address[1] for n, p in probes.items()}
        test = Exercise(root, tool, selected, ports, data.server_address[1])
        peer = probes[test.other]
        peer.denied.set()
        with test.run():
            test.expect("HELD", "unavailable")
            require(test.command("review") == "HELD", "unhealthy route reviewed")
            test.denied()
            peer.denied.clear()
            test.expect("HELD", "healthy")
            test.denied()
            report("HELD   Both checks pass. New connections are still closed.",
                   "HELD   양쪽 검사 통과. 아직 연결할 수 없습니다.")
            ref = test.review()
            test.review()
            require(test.command(f"approve {tool} {selected} {ref}") == "HELD", "old review accepted")
            require(test.command(f"approve {tool} {test.other} {test.review()}") == "HELD", "wrong target")
            ref = test.review()
            require(test.command(f"approve unknown {selected} {ref}") == "HELD", "wrong service accepted")
            require(test.command(f"approve {tool} {selected} {ref}") == "HELD", "bad attempt left a review")
            ref = test.review()
            require(test.command("hold") == "HELD", "hold failed")
            require(test.command(f"approve {tool} {selected} {ref}") == "HELD", "hold left a review")
            require(test.command(f"approve {tool} {selected} {test.review()} extra") == "HELD", "extra input")
            if expiry:
                ref = test.review()
                report("REVIEW Waiting 61 seconds for the reference to expire.",
                       "REVIEW 승인 번호가 만료될 때까지 61초 기다립니다.")
                time.sleep(61)
                require(test.command(f"approve {tool} {selected} {ref}") == "HELD", "expired review accepted")
            test.denied()
            test.approve()
            # The last check passed. A subsequent check that has only
            # started must not revoke the operator's approval.
            peer.pause.set()
            require(peer.started.wait(6), "no subsequent check after approval")
            try:
                with test.session():
                    report(f"OPEN   Approved {selected}. The client received {selected}.",
                           f"OPEN   {selected} 승인 후 클라이언트가 {selected}의 응답을 받았습니다.")
            finally:
                peer.pause.clear()
                peer.resume.set()
            with test.session() as client:
                peer.denied.set()
                require(not receive(client), "old session survived failure")
            wait(lambda: test.checked("DOWN"), "peer loss missed")
            peer.denied.clear()
            wait(lambda: test.checked("UP"), "peer never recovered")
            test.denied()
            test.expect("HELD", "healthy")
            report("HELD   The peer returned. The old session is gone and new ones are blocked.",
                   "HELD   상대 서버가 돌아왔습니다. 기존 연결이 끊겼고 새 연결도 막혀 있습니다.")
            ref = test.review()
            probes[selected].denied.set()
            wait(lambda: test.checked("DOWN"), "selected node loss missed")
            probes[selected].denied.clear()
            wait(lambda: test.checked("UP"), "selected node never recovered")
            require(test.command(f"approve {tool} {selected} {ref}") == "HELD", "pre-outage approval reused")
            for fault in (peer.bad_text, peer.wrong_role):
                test.approve()
                fault.set()
                test.expect("HELD", "unavailable")
                test.denied()
                fault.clear()
                test.expect("HELD", "healthy")
                test.denied()
            report("HELD   The old review, a wrong role and an unexpected response were all rejected.",
                   "HELD   이전 승인 번호, 잘못된 역할, 예상과 다른 응답을 모두 거부했습니다.")
            ref = test.review()
            command = f"approve {tool} {selected} {ref}"
            require(test.command(command) == f"OPEN {tool} {selected}", "approval refused")
            with test.session() as client:
                require(test.command("hold") == "HELD" and not receive(client), "hold left a session open")
            test.denied()
            require(test.command(command) == "HELD", "approval replayed")
            test.approve()
        with test.run():
            test.expect("HELD", "healthy")
            test.denied()
        report("PASS   Hold closed the client session. Restart left the route closed.",
               "PASS   수동 차단으로 기존 연결을 끊었습니다. 재시작 후에도 경로가 닫혀 있습니다.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("tool", choices=sorted(TOOLS))
    parser.add_argument("node", choices=["A", "B"])
    parser.add_argument("--expiry", action="store_true", help="also wait for a real review to expire")
    parser.add_argument("--lang", choices=["en", "ko"], default="en")
    options = parser.parse_args()
    try:
        exercise(options.tool, options.node, options.expiry, options.lang)
    except FileNotFoundError as error:
        if error.filename != "haproxy":
            raise
        sys.exit("HAProxy with Lua is required. Check haproxy -vv.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f"Stopped: {error}")
