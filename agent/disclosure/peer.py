#!/usr/bin/env python3
"""Peer (intra-cloud / WAN) disclosure: HTTP requests to other v6lure instances over IPv6.

Goal: leave the source address on wide-area paths between regions. Targets must be
*disclosure* instances or dedicated sinks; do NOT point this at control instances,
otherwise they stop being pristine controls (a pitfall of the original prototype).

    peer.py --targets peers.txt --out run.jsonl
peers.txt: one IPv6 address per line.
"""
from __future__ import annotations

import argparse

import requests

from common import JsonlWriter, force_ipv6_urllib3, global_ipv6, is_ipv6


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=3)
    a = ap.parse_args(argv)
    force_ipv6_urllib3()
    me = global_ipv6()
    w = JsonlWriter(a.out)
    w.write(event="start", module="peer", disclosed_ipv6=me)
    for t in (l.strip() for l in open(a.targets)):
        if not t or t.startswith("#"):
            continue
        if not is_ipv6(t):
            w.write(target=t, error="not-ipv6-skipped")
            continue
        try:
            r = requests.get(f"http://[{t}]/", timeout=a.timeout)
            w.write(target=t, status=r.status_code)
        except requests.RequestException as e:
            w.write(target=t, error=type(e).__name__)
    w.close()


if __name__ == "__main__":
    main()
