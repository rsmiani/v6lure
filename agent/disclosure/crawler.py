#!/usr/bin/env python3
"""Crawler disclosure: fetch IPv6-enabled popular websites over IPv6 only.

Goal: leave the honeypot's IPv6 address in web server logs, CDN analytics and any
pipeline that shares them. Each record logs the local (source) address actually used.

    crawler.py --sites ipv6_sites.csv --out run.jsonl [--timeout 5] [--limit N]
CSV format: rank,url   (build it with agent/data/build_lists.py)
"""
from __future__ import annotations

import argparse
import csv
import time

import requests

from common import JsonlWriter, force_ipv6_urllib3, global_ipv6, is_ipv6

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sites", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=5)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)

    force_ipv6_urllib3()
    me = global_ipv6()
    w = JsonlWriter(a.out)
    w.write(event="start", module="crawler", disclosed_ipv6=me)
    rows = list(csv.reader(open(a.sites)))
    if rows and not rows[0][0].isdigit():
        rows = rows[1:]
    if a.limit:
        rows = rows[: a.limit]
    s = requests.Session()
    s.headers["User-Agent"] = UA
    ok = v6 = 0
    for rank, url in rows:
        url = url if url.startswith("http") else f"https://{url}"
        t0 = time.time()
        try:
            r = s.get(url, timeout=a.timeout, stream=True)
            sock = r.raw._connection.sock if r.raw._connection else None
            local = sock.getsockname()[0] if sock else None
            peer = sock.getpeername()[0] if sock else None
            r.close()
            ok += 1
            v6 += bool(local and is_ipv6(local))
            w.write(rank=rank, url=url, status=r.status_code, local=local, peer=peer, rtt=round(time.time() - t0, 3))
        except requests.RequestException as e:
            w.write(rank=rank, url=url, error=type(e).__name__)
    w.write(event="end", fetched=ok, fetched_over_ipv6=v6, total=len(rows))
    w.close()


if __name__ == "__main__":
    main()
