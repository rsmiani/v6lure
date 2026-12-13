# Architecture

```mermaid
flowchart LR
  subgraph M[Management host]
    CLI[v6lure CLI] --> GC[gcloud]
    CLI --> H[history check<br/>crt.sh / Shodan / Censys]
  end
  GC -- IPv4 :2222 only --> I1 & I2
  subgraph GCP[Google Cloud, N regions]
    I1[control instance<br/>/64, no disclosure]
    I2[disclosure instance<br/>/64, role from metadata]
  end
  I2 -- IPv6 only --> T[(web sites / resolvers /<br/>peers / search engines)]
  S((Internet scanners)) -- IPv6 any port --> I1 & I2
```

## Instance internals

```
boot ─► bootstrap.sh ─► packages, Cowrie, sshd:2222, ip6tables redirects, TLS cert
start ─► v6lure-agent start
          1. tcpdump  (ip6, rotated daily)           ← first, so nothing is missed
          2. Cowrie   [::]:22022/22023  ← 22/23
          3. web      [::]:28080/28443  ← 80/443   (IPV6_V6ONLY socket)
          4. cron     disclosure role × runs/day at random times
```

## Design decisions

* **One /64 per instance.** Mirrors a typical cloud VM and isolates instances from each other's
  footprint. The instance receives the first address of its subnet (a low-byte address, the kind
  scanners favor).
* **IPv6 for honeypots, IPv4 for management.** Without this separation, a honeypot would be found
  through trivial IPv4 sweeps and the experiment would measure nothing about IPv6.
* **Everything generated from one YAML.** `v6lure plan` shows the exact `gcloud` commands; the
  command builders in `v6lure/gcp.py` are pure functions and are unit-tested.
* **Role as metadata.** The prototype inferred roles from hostnames; metadata is explicit and
  auditable (`gcloud compute instances describe`).
* **Every disclosure action is logged with its source address**, so the transport (IPv6 vs IPv4)
  can be verified afterwards from logs alone.
