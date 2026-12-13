"""Address-history check (lesson L2 of the paper).

Cloud providers recycle IPv6 subnets across tenants. Scanners remember addresses they
learned earlier (e.g., from a previous tenant's TLS certificate) and revisit them.
Before an experiment starts, check whether the assigned addresses already have a public
footprint, and discard tainted ones.

Sources queried (all optional, all passive):
  * crt.sh  - Certificate Transparency entries whose identities contain the address
              (IP addresses appear in the Subject Alternative Name of some certificates).
  * Shodan  - host record, if SHODAN_API_KEY is set.
  * Censys  - host record, if CENSYS_API_ID / CENSYS_API_SECRET are set.
"""
from __future__ import annotations

import ipaddress
import json
import os
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

UA = {"User-Agent": "v6lure-history-check/1.0 (research; +https://github.com/rsmiani/v6lure)"}


@dataclass
class Footprint:
    address: str
    ct_entries: list[dict] = field(default_factory=list)
    shodan: dict | None = None
    censys: dict | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def tainted(self) -> bool:
        return bool(self.ct_entries or self.shodan or self.censys)


def _get(url: str, headers: dict | None = None, timeout: int = 30):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https hosts)
        return json.loads(r.read().decode() or "null")


def ct_lookup(addr: str) -> list[dict]:
    q = urllib.parse.quote(addr)
    data = _get(f"https://crt.sh/?q={q}&output=json") or []
    return [{"id": e.get("id"), "issuer": e.get("issuer_name"), "names": e.get("name_value"),
             "not_before": e.get("not_before"), "not_after": e.get("not_after")} for e in data]


def shodan_lookup(addr: str, key: str) -> dict | None:
    try:
        return _get(f"https://api.shodan.io/shodan/host/{addr}?key={key}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def censys_lookup(addr: str, api_id: str, secret: str) -> dict | None:
    import base64
    tok = base64.b64encode(f"{api_id}:{secret}".encode()).decode()
    try:
        return _get(f"https://search.censys.io/api/v2/hosts/{addr}", {"Authorization": f"Basic {tok}"})
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def check(addr: str) -> Footprint:
    addr = str(ipaddress.IPv6Address(addr))
    fp = Footprint(addr)
    # crt.sh stores IP SANs in their textual form; try compressed and exploded spellings.
    seen = set()
    for spelling in {addr, ipaddress.IPv6Address(addr).exploded}:
        try:
            for e in ct_lookup(spelling):
                if e["id"] not in seen:
                    seen.add(e["id"])
                    fp.ct_entries.append(e)
        except Exception as e:  # network errors must not abort a batch
            fp.errors.append(f"crt.sh: {e}")
    if key := os.environ.get("SHODAN_API_KEY"):
        try:
            fp.shodan = shodan_lookup(addr, key)
        except Exception as e:
            fp.errors.append(f"shodan: {e}")
    if (cid := os.environ.get("CENSYS_API_ID")) and (cs := os.environ.get("CENSYS_API_SECRET")):
        try:
            fp.censys = censys_lookup(addr, cid, cs)
        except Exception as e:
            fp.errors.append(f"censys: {e}")
    return fp
