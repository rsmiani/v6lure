#!/usr/bin/env python3
"""Build the disclosure target lists used by the crawler and DNS modules.

  build_lists.py sites     --top1m top-1m.csv --n 2000 --out ipv6_sites.csv
  build_lists.py resolvers --candidates resolvers.txt --n 2000 --out ipv6_resolvers.txt

`sites` keeps the first N domains (in rank order) that publish an AAAA record and
answer HTTPS over IPv6. Input: any "rank,domain" list (e.g., Cisco Umbrella or Tranco).
`resolvers` keeps the first N *IPv6* resolver addresses that answer an AAAA query for
google.com. Candidate lists such as public-dns.info are mostly IPv4: the IPv4 entries
are discarded here on purpose (see docs/lessons.md, L4).
Run from an IPv6-capable host.
"""
import argparse, csv, ipaddress, socket, sys
import dns.message, dns.query, dns.rdatatype, requests
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "disclosure"))
from common import force_ipv6_urllib3

def sites(a):
    force_ipv6_urllib3(); out = []
    for rank, dom in csv.reader(open(a.top1m)):
        try:
            socket.getaddrinfo(dom, 443, socket.AF_INET6)
            requests.head(f"https://{dom}", timeout=4, allow_redirects=True)
            out.append((rank, f"https://{dom}")); print(len(out), dom, flush=True)
        except Exception:
            continue
        if len(out) >= a.n: break
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["rank", "url"]); w.writerows(out)

def resolvers(a):
    out = []
    for line in open(a.candidates):
        ip = line.strip().split(",")[0]
        try:
            if ipaddress.ip_address(ip).version != 6: continue
            r = dns.query.udp(dns.message.make_query("google.com", dns.rdatatype.AAAA), ip, timeout=3)
            if r.answer: out.append(ip); print(len(out), ip, flush=True)
        except Exception:
            continue
        if len(out) >= a.n: break
    open(a.out, "w").write("\n".join(out) + "\n")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("sites"); s.add_argument("--top1m", required=True); s.add_argument("--n", type=int, default=2000); s.add_argument("--out", required=True)
    r = sp.add_parser("resolvers"); r.add_argument("--candidates", required=True); r.add_argument("--n", type=int, default=2000); r.add_argument("--out", required=True)
    a = ap.parse_args(); sites(a) if a.cmd == "sites" else resolvers(a)
