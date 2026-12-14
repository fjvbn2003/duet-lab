"""Immutable event fixtures and backup commands for disposable Duet pairs."""

import base64
import http.client
import json
import re

from .arena import LabError
from .trials import Trial

QUERIES = {
    "postgres": r"SELECT id::text || chr(9) || encode(convert_to(value,'UTF8'),'hex') FROM events ORDER BY id",
    "mariadb": "SELECT id, HEX(value) FROM app.events ORDER BY id",
    "clickhouse": "SELECT id, hex(value) FROM app.events ORDER BY id",
}
# This reads only the four synthetic keys in a disposable server.
VALKEY = [
    "--raw",
    "EVAL_RO",
    r"""
local rows = {}
for _, key in ipairs(redis.call("KEYS", "event:*")) do
    local raw = redis.call("GET", key)
    local bytes = string.gsub(raw, ".", function(c) return string.format("%02x",string.byte(c)) end)
    table.insert(rows, string.sub(key, 7).."\t"..bytes)
end
return rows
""",
    "0",
]
ETCD = ["get", "event/", "--prefix", "--consistency=s", "-w", "json"]


def columns(text):
    """Parse integer IDs and HEX-encoded payloads without stripping value bytes."""
    result = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([1-9][0-9]{0,7})\t((?:[0-9a-fA-F]{2}){1,64})", line)
        if not match or int(match[1]) in result:
            raise LabError("Unexpected or duplicate event in the test export.")
        result[int(match[1])] = bytes.fromhex(match[2])
    return result


def etcd_rows(text):
    try:
        data = json.loads(text)
        # Protobuf JSON can omit both fields for an empty range on a lagging learner.
        if "count" not in data and "kvs" not in data and data.get("header") and not data.get("more"):
            return {}
        count = data["count"]
        rows = data.get("kvs", [])
        if data.get("more") or type(count) is not int or not isinstance(rows, list) or count != len(rows):
            raise ValueError
        lines = []
        for row in rows:
            key = base64.b64decode(row["key"], validate=True).decode("ascii")
            if not key.startswith("event/"):
                raise ValueError
            lines.append(key[6:] + "\t" + base64.b64decode(row["value"], validate=True).hex())
        return columns("\n".join(lines))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise LabError("Invalid etcd event response.") from exc


def filenames(data):
    try:
        listing = json.loads(data)
        if listing["Path"] != "/events" or listing.get("ShouldDisplayLoadMore") or not listing["Entries"]:
            raise ValueError
        result = {}
        for entry in listing["Entries"]:
            match = re.fullmatch(r"/events/([1-9][0-9]{0,7})\.txt", entry["FullPath"])
            if (
                not match
                or int(match[1]) in result
                or type(entry["FileSize"]) is not int
                or not 0 < entry["FileSize"] <= 64
            ):
                raise ValueError
            result[int(match[1])] = entry["FileSize"]
        return result
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise LabError("Invalid or incomplete filer event listing.") from exc


class EventTrial(Trial):
    def write_event(self, i):
        if self.engine == "seaweedfs":
            self.filer("a", f"v{i}", filename=f"{i}.txt")
        elif self.engine in ("valkey", "etcd"):
            op, key = ("SET", f"event:{i}") if self.engine == "valkey" else ("put", f"event/{i}")
            if self.query("a", op, key, f"v{i}") != "OK":
                raise LabError("Test write was not acknowledged.")
        else:
            self.write(f"v{i}")

    def events(self, node):
        if self.engine == "etcd":
            return etcd_rows(self.query(node, *ETCD))
        if self.engine == "valkey":
            return columns(self.query(node, *VALKEY))
        if self.engine != "seaweedfs":
            return columns(self.query(node, QUERIES[self.engine]))
        conn = http.client.HTTPConnection("127.0.0.1", self.ports[node], timeout=10)
        try:
            conn.request("GET", "/events/?limit=64", headers={"Accept": "application/json"})
            response = conn.getresponse()
            if response.status == 404:
                return {}
            if response.status != 200:
                raise LabError("Cannot read the filer event directory.")
            sizes = filenames(response.read(128 * 1024))
        finally:
            conn.close()
        values = {i: self.filer(node, filename=f"{i}.txt").encode() for i in sizes}
        if any(len(values[i]) != size for i, size in sizes.items()):
            raise LabError("Filer response length differs from the directory listing.")
        return values

    def backup(self, path):
        cid = self.a.ids[self.a.name("a")]
        if self.engine == "etcd":
            self.tool("backup", *self.cli, "--to", str(path), timeout=120)
            return
        if self.engine == "seaweedfs":
            with path.open("x", encoding="ascii") as f:
                for i, payload in sorted(self.events("a").items()):
                    f.write(f"{i}\t{payload.hex()}\n")
            return

        def execute(*args):
            self.a.docker("exec", cid, *args, timeout=120)

        source = "/tmp/duet.backup"
        if self.engine == "postgres":
            execute(
                "pg_dump",
                "-U",
                "postgres",
                "-Fc",
                "--no-publications",
                "--no-subscriptions",
                "--no-owner",
                "-f",
                source,
                "app",
            )
        elif self.engine == "mariadb":
            execute(
                "sh",
                "-ec",
                "mariadb-dump --defaults-extra-file=/etc/mariaduet/local.cnf "
                "--single-transaction --quick --skip-lock-tables --databases app > /tmp/duet.backup",
            )
        elif self.engine == "clickhouse":
            execute(
                "sh",
                "-ec",
                "clickhouse-client --config-file /etc/clickduet/client.xml "
                "-q 'SELECT id, value FROM app.events ORDER BY id FORMAT Native' > /tmp/duet.backup",
            )
        elif self.engine == "valkey":
            if self.query("a", "SAVE") != "OK":
                raise LabError("Valkey did not confirm SAVE.")
            source = "/data/dump.rdb"
            execute("valkey-check-rdb", source)
        else:
            raise LabError("Unknown backup engine.")
        self.a.docker("cp", cid + ":" + source, str(path))
