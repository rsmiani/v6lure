# Disclosure methods

A *disclosure method* is anything an instance does to make its IPv6 address known. Each instance
has exactly one role, set in the experiment YAML and passed to the instance as metadata.
Disclosure runs `disclosure_runs_per_day` times a day, each at a random time inside its slot.

| Role | Module | Footprint it tries to leave | Target list |
|---|---|---|---|
| `control` | — | none (baseline) | — |
| `crawler` | `agent/disclosure/crawler.py` | web server / CDN logs and analytics of popular sites | `agent/data/ipv6_sites.csv` |
| `dns` | `agent/disclosure/dns_probe.py` | resolver logs, passive DNS, DNS backscatter | `agent/data/ipv6_resolvers.txt` |
| `peer` | `agent/disclosure/peer.py` | on-path observers between cloud regions | `agent/data/peers.txt` |
| `search-engines` | `agent/disclosure/search_engines.py` | Censys / Shodan host lookups | instance's own address |
| `forums` | manual | posts mentioning the address | see below |

## Building target lists

```bash
# popular IPv6-enabled websites (input: any "rank,domain" top list, e.g. Tranco or Umbrella)
python agent/data/build_lists.py sites --top1m top-1m.csv --n 2000 --out agent/data/ipv6_sites.csv
# open resolvers reachable over IPv6 (input: e.g. https://public-dns.info/nameservers.csv)
python agent/data/build_lists.py resolvers --candidates nameservers.csv --n 2000 --out agent/data/ipv6_resolvers.txt
```

Run both from an IPv6-capable host. Expect far fewer than 2,000 IPv6 resolvers: public lists are
overwhelmingly IPv4 (see lessons, L4).

## Forum posts (Exp. A)

Posting is manual by design. In the paper we posted one question per forum, once, at the start:
three dark-web forums (Hidden Answers, Raddle, Deep Answers) and three surface-web forums (Nulled,
Black Hat World, Hacknology). Question templates used (address replaced by `<ADDR>`):

* "I got a problem, someone using this IP address: `<ADDR>` tried to hack me, can someone help me?"
* "How can I find the hostname for this IP address `<ADDR>`?"
* "Why is this scan not working? `nmap -sS <ADDR>`"
* "How can I scan this IP address `<ADDR>`?"
* "I am seeing unusual network traffic from `<ADDR>`, is this something to be concerned about?"

Only post addresses of honeypots you control, never third-party addresses.

## Methods we did not implement (but recommend)

The literature shows these *do* attract IPv6 scanners: AAAA records in open TLD zone files,
TLS certificates logged in CT, top-list entries, IPv6 Hitlist entries, and BGP announcements
of fresh prefixes. They are natural next roles for v6lure; contributions welcome.
