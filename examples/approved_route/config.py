"""Print a single-destination HAProxy configuration. Never connect or install it."""
import argparse
import ipaddress
from typing import NamedTuple


class Profile(NamedTuple):
    listen: int
    data: int
    probe: int
    selected: tuple
    peer: tuple


# A negative writer response alone cannot distinguish a standby from a broken probe.
HEALTH = ("/health", 200)
WRITER = ("/writer", 200)
CLOSED = ("/writer", 503)
FILER = ("/filer", 200)
TOOLS = {
    "pgduet": Profile(16432, 5432, 8432, (HEALTH, WRITER), (HEALTH, CLOSED)),
    "mariaduet": Profile(13307, 3306, 8306, (HEALTH, WRITER), (HEALTH, CLOSED)),
    "valkeyduet": Profile(16379, 6379, 8009, (HEALTH, ("/primary", 200)), (HEALTH, ("/replica", 200))),
    "weedduet": Profile(18888, 8888, 8889, (HEALTH, FILER), (HEALTH, FILER)),
    "clickduet": Profile(18123, 8123, 8124, (("/read", 200), ("/lead", 200)), (("/read", 200), ("/lead", 503))),
}


# A 503 from a failed probe must not count as confirmation of a role.
PEER_REFUSAL = {
    "pgduet": "no: writer_missing",
    "mariaduet": "no: not_selected read_only",
    "clickduet": "no: not_lead",
}


def health_body(tool, status):
    return "yes" if status == 200 else PEER_REFUSAL[tool]


def host(value):
    addr = ipaddress.IPv4Address(value)
    if addr.is_unspecified or addr.is_multicast or addr.is_reserved or addr.is_loopback or addr.is_link_local:
        raise ValueError("expected a unicast IPv4 address on the service network")
    return str(addr)


def render(tool, target, a, b):
    profile = TOOLS[tool]
    a, b = host(a), host(b)
    if target not in ("A", "B") or a == b:
        raise ValueError("select A or B and supply two distinct addresses")
    address, other = (a, b) if target == "A" else (b, a)
    checks = []
    for connect, rules in ((f"addr {other} port {profile.probe}", profile.peer),
                           (f"port {profile.probe}", profile.selected)):
        for path, status in rules:
            body = health_body(tool, status)
            checks.extend((
                "http-check connect " + connect,
                "http-check send meth GET uri " + path,
                f"http-check expect status {status}",
                f"http-check expect hdr name content-length value -m str {len(body) + 1}",
                f'http-check expect string "{body}\\n"',
            ))
    checks = "\n    ".join(checks)
    return f"""global
    stats socket /run/duet-route/{tool}.sock mode 600 level admin
    tune.lua.bool-sample-conversion normal
    lua-load /etc/duet-route/approval.lua {tool}

defaults
    mode tcp
    retries 0
    timeout connect 2s
    timeout check 2s
    timeout client 1h
    timeout server 1h

frontend application
    bind 127.0.0.1:{profile.listen}
    tcp-request content reject unless {{ lua.duet-approved -m bool }}
    default_backend {tool}

backend {tool}
    option httpchk
    {checks}
    server {target} {address}:{profile.data} check init-state fully-down inter 2s fall 1 rise 2 on-marked-down shutdown-sessions
"""


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("tool", choices=sorted(TOOLS))
    cli.add_argument("target", choices=("A", "B"))
    for name in ("a", "b"):
        cli.add_argument("--" + name, required=True, metavar="IPv4", action="append")
    args = cli.parse_args()
    if len(args.a) != 1 or len(args.b) != 1:
        cli.error("supply each address once")
    try:
        text = render(args.tool, args.target, args.a[0], args.b[0])
    except ValueError as error:
        cli.error(str(error))
    print(text, end="")


if __name__ == "__main__":
    main()
