#!/usr/bin/env python3
"""DNS disclosure: send AAAA queries to open resolvers *over IPv6*.

Goal: make the honeypot's IPv6 address appear in resolver logs, passive-DNS feeds,
or as DNS backscatter. IPv4 resolver addresses are skipped and counted, because a
query to an IPv4 resolver discloses the IPv4 address, not the IPv6 one.

    dns_probe.py --resolvers ipv6_resolvers.txt --out run.jsonl [--qname google.com]
"""
from __future__ import annotations

import argparse

import dns.exception
import dns.message
import dns.query
import dns.rdatatype

from common import JsonlWriter, global_ipv6, is_ipv6


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--resolvers", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--qname", default="google.com")
    ap.add_argument("--timeout", type=float, default=3)
    a = ap.parse_args(argv)

    me = global_ipv6()
    servers = [l.strip() for l in open(a.resolvers) if l.strip() and not l.startswith("#")]
    v6 = [s for s in servers if is_ipv6(s)]
    w = JsonlWriter(a.out)
    w.write(event="start", module="dns", disclosed_ipv6=me, resolvers=len(servers),
            ipv6_resolvers=len(v6), skipped_ipv4=len(servers) - len(v6))
    answered = 0
    for srv in v6:
        q = dns.message.make_query(a.qname, dns.rdatatype.AAAA)
        try:
            r = dns.query.udp(q, srv, timeout=a.timeout, source=me)
            ans = [rr.to_text() for rrset in r.answer for rr in rrset]
            answered += bool(ans)
            w.write(resolver=srv, rcode=r.rcode(), answers=ans, source=me)
        except (dns.exception.DNSException, OSError) as e:
            w.write(resolver=srv, error=type(e).__name__, source=me)
    w.write(event="end", queried=len(v6), answered=answered)
    w.close()


if __name__ == "__main__":
    main()
