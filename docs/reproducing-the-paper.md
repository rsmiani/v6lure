# Reproducing the paper

| | Exp. A (2023) | Exp. B (2024) |
|---|---|---|
| Dates | Oct 6 – Nov 11, 2023 (37 days) | Jul 14 – Sep 25, 2024 (74 days; disclosure stopped Aug 22) |
| Regions | us-west1, europe-west1, asia-east1, southamerica-east1, me-west1 | same |
| Groups | search-engines, forums, control | crawler, dns, peer, control |
| Instances | 15 × e2-small, Debian 11, one /64 each | 20 × e2-small |
| Services | Cowrie | Cowrie, web honeypot, tcpdump |

## Using the current code

Create `expA.yaml` / `expB.yaml` from `config/example.yaml` with the groups above, then follow the
Quick start in the README. Differences from the original runs are intentional fixes (lessons, L4):
IPv6-only resolvers, enforced IPv6 transport, peers that never target controls.

## Using the original code

`legacy/` contains the prototype exactly as deployed (formerly named *trigona*), with two changes:
the management IPv4 address and a certificate passphrase were scrubbed, and real instance
addresses in `legacy/request/internalIP.csv` were replaced by documentation addresses.
Entry points: `legacy/maintrigona.py` (interactive menu driving gcloud) and
`legacy/runningAll.py` (per-instance orchestrator triggered by cron at 00:00 and 12:00).
Read `docs/lessons.md` first: it lists the known pitfalls of this code.

**Note on Exp. A.** The repository history starts in July 2024, so `legacy/` reflects the code of
Exp. B. Exp. A (2023) used the same provisioning approach with Cowrie only; its two disclosure
scripts (Shodan and Censys host lookups, also printed in the dissertation's appendices) are in
`legacy/expA/` with API credentials removed.
