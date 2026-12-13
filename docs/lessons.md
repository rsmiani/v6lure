# Lessons learned and pitfalls

These notes expand Section V of the paper and list pitfalls we found in our own prototype
(`legacy/`) during a post-hoc code review. The current code is designed to prevent each of them.

## L1. Client-side footprints are not publication

Querying resolvers, crawling websites, looking an address up in Censys/Shodan or mentioning it
in forums did not lead any scanner to our hosts. Scanners harvest *indexes*: TLD zone files,
Certificate Transparency logs, top lists, hitlists, BGP. If you want to be found, publish
deliberately (AAAA record in an open zone, a certificate, a hitlist entry). If you want to stay
hidden, avoid exactly those.

## L2. Cloud IPv6 addresses carry history

Providers recycle subnets across tenants and scanners remember addresses. In 2024 the only
scanned instance was a **control**: a scanner operator confirmed it had learned the address from
the Subject Alternative Name of a TLS certificate presented by an earlier tenant, weeks before our
experiment started.

What to do:

* run `v6lure history` right after `deploy`; recreate instances (new subnet) for tainted addresses;
* repeat the check right before `resume`, because instances may be parked for weeks;
* always keep control instances (the config loader enforces it) — they are how you detect this.

## L3. Capture packets, not only application logs

The scanner never completed TCP handshakes, so Cowrie and the web honeypot logged 121 connections
while tcpdump recorded 755,453 attempts. The agent starts the capture before any honeypot.

## L4. Verify that disclosure traffic really uses IPv6

Problems found in `legacy/` after the experiments:

| Pitfall in the prototype | Effect | Fix in v6lure |
|---|---|---|
| `DNS/nameservers.txt`: only **46 of 2,000** resolvers had IPv6 addresses | ~98% of "DNS disclosure" queries left over IPv4 and exposed the IPv4 address | `dns_probe.py` skips IPv4 resolvers and logs counts; `build_lists.py` keeps IPv6 resolvers only |
| `crawler.py`: `force_ipv6()` assigned a local variable and never patched urllib3 | IPv6 was preferred by the OS but IPv4 fallback was possible | `force_ipv6_urllib3()` patches `allowed_gai_family`; each fetch logs its local address |
| `crawler.py` read `sitesipv6.csv`, a file renamed in the repository on the experiment's start day | depends on when instances cloned the repo — check crawler logs | single list `agent/data/ipv6_sites.csv`; agent fails loudly if missing |
| `request/` (peer) targets were the **control** instances | controls received client traffic, weakening them as controls | `peer.py` documents and enforces "no controls" |
| instances identified their role by substring of the hostname | fragile naming | role passed as instance metadata |

## L5. Read payloads before counting attacks

Nine Cowrie "successful logins" carried `GET / HTTP/1.1` as username and a `Host:` header as
password: an HTTP prober hitting port 23. Count attacks only after inspecting payloads.

## L6. Attribute sources

Most IPv6 visitors are research networks and acknowledged scanners. Check rDNS, WHOIS and the
operator's website — and simply ask them. The operator's reply resolved our main anomaly.
