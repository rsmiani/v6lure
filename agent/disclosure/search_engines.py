#!/usr/bin/env python3
"""Search-engine disclosure: look up the honeypot address in Shodan and Censys.

Hypothesis tested in the paper (Exp. A): host lookups might trigger indexing.
Result: they did not; both APIs returned "not found" for 37 days. The module is kept
for replication and as a cheap indexing monitor (a record appearing later is a signal).

    search_engines.py --out run.jsonl     # needs SHODAN_API_KEY and/or CENSYS_API_ID/SECRET
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from common import JsonlWriter, global_ipv6  # noqa: E402
from v6lure.history import censys_lookup, shodan_lookup  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--address", help="defaults to this host's global IPv6 address")
    a = ap.parse_args(argv)
    addr = a.address or global_ipv6()
    w = JsonlWriter(a.out)
    if key := os.environ.get("SHODAN_API_KEY"):
        try:
            rec = shodan_lookup(addr, key)
            w.write(engine="shodan", address=addr, found=bool(rec), ports=(rec or {}).get("ports"))
        except Exception as e:
            w.write(engine="shodan", address=addr, error=str(e))
    if (cid := os.environ.get("CENSYS_API_ID")) and (cs := os.environ.get("CENSYS_API_SECRET")):
        try:
            rec = censys_lookup(addr, cid, cs)
            w.write(engine="censys", address=addr, found=bool(rec))
        except Exception as e:
            w.write(engine="censys", address=addr, error=str(e))
    w.close()


if __name__ == "__main__":
    main()
