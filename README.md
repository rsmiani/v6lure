# v6lure

**IPv6-only cloud honeypots for address-disclosure experiments.**

[![tests](https://github.com/rsmiani/v6lure/actions/workflows/tests.yml/badge.svg)](https://github.com/rsmiani/v6lure/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green)

An IPv6 /64 holds 2<sup>64</sup> addresses, so nobody scans a host whose address has not leaked somewhere.
That protects ordinary servers, but it also means an IPv6 honeypot that nobody knows about records nothing.
**v6lure** deploys fleets of IPv6-only honeypots on Google Cloud, attaches a *disclosure method* to each
instance (a way of making its address known), keeps *control* instances that disclose nothing, and
captures everything that arrives: application-layer interactions **and** full packet traces.

It is the framework behind the paper:

> L. T. Mundim, I. S. Sendin, R. S. Miani. *Nobody Knocks: Lessons Learned from Trying to Get IPv6
> Honeypots Found in the Public Cloud.* Submitted to IEEE/IFIP NOMS 2027 (Experience Session).

and the earlier preliminary analysis published at IEEE CCNC 2025
([doi:10.1109/CCNC54725.2025.10975924](https://doi.org/10.1109/CCNC54725.2025.10975924)).

---

## What it does

```
                      ┌─────────────── management host (IPv4 allow-list) ───────────────┐
                      │  v6lure CLI: plan · deploy · history · agent · collect · destroy│
                      └───────────────┬─────────────────────────────────────────────────┘
                                      │ gcloud (IPv4, port 2222 only)
        ┌─────────────────────────────┼─────────────────────────────┐
        ▼                             ▼                             ▼
  region A                      region B                      region …
  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
  │ control      │ │ crawler      │ │ dns          │ │ peer         │   one /64 per instance
  │ ─ no disclose│ │ ─ fetch 2k   │ │ ─ AAAA query │ │ ─ HTTP to    │   IPv6: all ports open
  │              │ │   IPv6 sites │ │   IPv6 resol.│ │   peers      │   IPv4: closed
  ├──────────────┴─┴──────────────┴─┴──────────────┴─┴──────────────┤
  │ honeypots on every instance:  Cowrie SSH/Telnet (22,23)  ·  HTTP/HTTPS login (80,443)  │
  │ capture on every instance:    tcpdump (all IPv6 traffic) ·  JSON logs per service      │
  └────────────────────────────────────────────────────────────────┘
```

| Component | Where | What it does |
|---|---|---|
| `v6lure` CLI | your machine | Builds every `gcloud` command from one YAML file; `plan` prints them, `deploy` runs them. |
| `v6lure history` | your machine | **Address-history check**: looks up each assigned IPv6 address in Certificate Transparency (crt.sh), Shodan and Censys *before* the experiment starts. |
| `agent/bootstrap.sh` | instance | Startup script: installs Cowrie, moves real SSH to 2222, IPv6-only port redirects, TLS cert. Idempotent. |
| `agent/v6lure-agent` | instance | Starts packet capture first, then honeypots, then the disclosure schedule (role read from instance metadata). |
| `agent/services/web_honeypot.py` | instance | IPv6-only HTTP/HTTPS login page; logs every request (headers, credentials) as JSON lines. |
| `agent/disclosure/*` | instance | Disclosure modules: `crawler`, `dns_probe`, `peer`, `search_engines` (+ manual forum posts). Every module refuses IPv4 targets and logs the source address it actually used. |
| `analysis/` | your machine | pcap → unique attempts → daily / per-source / per-port tables and the paper's figures. |
| `legacy/` | — | The exact prototype code used in the 2023–2024 experiments (secrets and live addresses scrubbed). |

## Quick start

```bash
pip install -e ".[dev]"            # CLI + tests
cp config/example.yaml exp.yaml    # set project, regions, management_ipv4, groups
v6lure plan    -c exp.yaml         # review every gcloud command (nothing is executed)
v6lure deploy  -c exp.yaml         # network, /64 subnets, firewall, instances
v6lure history -c exp.yaml         # check assigned addresses for a public footprint
v6lure suspend -c exp.yaml         # park instances until the start date (optional)
v6lure resume  -c exp.yaml
v6lure agent   -c exp.yaml start   # honeypots + capture + disclosure schedule
v6lure collect -c exp.yaml -o data/
python analysis/pcap_to_attempts.py data/*/pcap/*.pcap --out results/
python analysis/plots.py --results results/ --out figs/
v6lure destroy -c exp.yaml
```

Requirements: Python ≥ 3.10 and the Google Cloud CLI (`gcloud`) authenticated to a project with
Compute Engine enabled. The analysis needs `tshark`, `pandas` and `matplotlib`.

## Configuration

```yaml
project: my-gcp-project
regions: [us-west1, europe-west1, asia-east1, southamerica-east1, me-west1]
management_ipv4: ["203.0.113.10/32"]   # validated: must be IPv4 and /24 or narrower
disclosure_runs_per_day: 2             # each run starts at a random time inside its slot
groups:
  - {name: control, role: control}     # mandatory: the loader refuses configs without controls
  - {name: crawler, role: crawler}
  - {name: dns,     role: dns}
  - {name: peer,    role: peer}
```

Roles: `control`, `crawler`, `dns`, `peer`, `search-engines`, `forums`. See
[docs/disclosure.md](docs/disclosure.md) for what each one does and how to build its target list.

## Data produced

```
/var/log/v6lure/
├── pcap/<host>-YYYYMMDD.pcap        # all IPv6 traffic, rotated daily
├── web/web.jsonl                    # one JSON object per HTTP(S) request
├── cowrie/  (→ /home/cowrie/cowrie/var/log/cowrie/cowrie.json)
└── disclosure/<ts>-<role>.jsonl     # every disclosure action, with the source address used
```

## What we learned running it (short version)

Full discussion in the paper and in [docs/lessons.md](docs/lessons.md).

1. **Leaving client-side footprints does not get an IPv6 address scanned.** 33 instances that crawled
   websites, queried resolvers, looked themselves up in Censys/Shodan, posted in forums or talked to
   each other attracted **no** scanner in 37–74 days.
2. **Cloud IPv6 addresses carry history.** The only instance scanned in 2024 was a *control*: its
   address had been published in a previous tenant's TLS certificate (IP SAN). One scanner then sent
   755k SYN probes to 5,060 ports. → run `v6lure history` before every experiment.
3. **Application logs hide almost everything.** Cowrie and the web honeypot saw 121 connections; the
   packet capture saw 755,453 attempts. Capture packets.
4. **Verify the transport of your disclosure traffic.** Dual-stack hosts and IPv4-heavy public lists
   silently turn "IPv6 disclosure" into IPv4 traffic. The modules here enforce and log IPv6.
5. **Inspect payloads before counting attacks.** Cowrie "successful logins" turned out to be HTTP
   request lines sent to port 23 by a protocol-agnostic prober.

## Ethics and safety

Honeypots are deliberately exposed systems. Read [docs/ethics.md](docs/ethics.md) before deploying:
no real services or data on honeypot instances, IPv4 closed, outbound traffic limited to the
disclosure modules, and published data must not contain addresses that now belong to other tenants
(the `legacy/` lists have been rewritten to the `2001:db8::/32` documentation prefix for this reason).

## Repository layout

```
v6lure/      CLI, config loader, gcloud command builders, address-history check
agent/       everything that runs on an instance (bootstrap, agent, honeypots, disclosure, lists)
analysis/    pcap processing and figures
config/      example experiment definition
docs/        architecture, disclosure methods, lessons, ethics, reproducing the paper
legacy/      original 2023–2024 prototype (formerly "trigona")
tests/       unit tests (run in CI)
```

## Citing

If you use v6lure, please cite the paper (see [CITATION.cff](CITATION.cff)).

## License

MIT, see [LICENSE](LICENSE). Cowrie is a separate project under its own license and is downloaded at
deployment time.
