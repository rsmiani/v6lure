"""Helpers shared by disclosure modules.

The single most important property of a disclosure run is that it actually leaves
an *IPv6* footprint. Dual-stack hosts silently fall back to IPv4, and many public
lists (e.g., of open resolvers) are mostly IPv4. A post-hoc review of the original
prototype showed that only 46 of the 2,000 resolvers it queried had IPv6 addresses
(see docs/lessons.md, L4). Every module here therefore (i) refuses IPv4 targets and
(ii) records the local source address of each connection so the transport can be
verified from the logs alone.
"""
from __future__ import annotations

import datetime as dt
import ipaddress
import json
import socket


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def is_ipv6(addr: str) -> bool:
    try:
        return ipaddress.ip_address(addr).version == 6
    except ValueError:
        return False


def global_ipv6() -> str | None:
    """Return the host's global IPv6 address (the one being disclosed)."""
    s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)
    try:
        s.connect(("2001:4860:4860::8888", 53))  # no packet is sent for UDP connect
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def force_ipv6_urllib3() -> None:
    """Make requests/urllib3 resolve and connect over IPv6 only (no IPv4 fallback)."""
    import urllib3.util.connection as conn
    conn.allowed_gai_family = lambda: socket.AF_INET6


class JsonlWriter:
    def __init__(self, path: str):
        self.f = open(path, "a")

    def write(self, **rec) -> None:
        self.f.write(json.dumps({"ts": now(), **rec}) + "\n")
        self.f.flush()

    def close(self) -> None:
        self.f.close()
