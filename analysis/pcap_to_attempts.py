#!/usr/bin/env python3
"""Turn v6lure pcaps into per-attempt records and daily summaries (paper, Sec. IV-B).

Pipeline (same logic as the paper):
  1. extract TCP/UDP header fields from every pcap with tshark;
  2. drop the provider's own infrastructure traffic (e.g., GCP logging/metadata);
  3. collapse packets into unique attempts = (day, stream, src, dst, sport, dport);
  4. write attempts.csv plus daily, per-source and per-port summaries.

    pcap_to_attempts.py data/*/pcap/*.pcap --exclude 2600:1900:0:0::/44 --out results/
Requires: tshark, pandas.
"""
from __future__ import annotations

import argparse
import io
import ipaddress
import subprocess
from pathlib import Path

import pandas as pd

FIELDS = ["frame.time_epoch", "frame.number", "tcp.stream", "ipv6.src", "ipv6.dst",
          "tcp.srcport", "tcp.dstport", "udp.srcport", "udp.dstport", "tcp.flags.syn", "tcp.flags.ack"]


def tshark(pcap: Path) -> pd.DataFrame:
    cmd = ["tshark", "-r", str(pcap), "-Y", "ipv6 && (tcp || udp)", "-T", "fields",
           "-E", "separator=,", "-E", "header=y", "-E", "occurrence=f"]
    for f in FIELDS:
        cmd += ["-e", f]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    df = pd.read_csv(io.StringIO(out))
    df["pcap"] = pcap.name
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pcaps", nargs="+", type=Path)
    ap.add_argument("--exclude", action="append", default=[], help="source prefixes to drop (repeatable)")
    ap.add_argument("--honeypot", action="append", default=[], help="honeypot address(es); only inbound kept")
    ap.add_argument("--out", type=Path, default=Path("results"))
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)

    df = pd.concat([tshark(p) for p in a.pcaps], ignore_index=True)
    print(f"packets: {len(df):,}")
    df["sport"] = df["tcp.srcport"].fillna(df["udp.srcport"])
    df["dport"] = df["tcp.dstport"].fillna(df["udp.dstport"])
    df["proto"] = df["tcp.srcport"].notna().map({True: "tcp", False: "udp"})
    if a.honeypot:
        df = df[df["ipv6.dst"].isin(a.honeypot)]
    nets = [ipaddress.ip_network(n) for n in a.exclude]
    if nets:
        keep = ~df["ipv6.src"].map(lambda s: any(ipaddress.ip_address(s) in n for n in nets))
        df = df[keep]
        print(f"after excluding {len(nets)} prefix(es): {len(df):,}")
    df["ts"] = pd.to_datetime(df["frame.time_epoch"], unit="s", utc=True)
    df["day"] = df["ts"].dt.date
    key = ["day", "pcap", "tcp.stream", "ipv6.src", "ipv6.dst", "sport", "dport"]
    att = df.sort_values("ts").drop_duplicates(key, keep="first")
    att["completed_handshake"] = att.groupby(key)["tcp.flags.ack"].transform("max").fillna(0).astype(bool) \
        if "tcp.flags.ack" in att else False
    print(f"unique attempts: {len(att):,}  sources: {att['ipv6.src'].nunique():,}  "
          f"ports: {att['dport'].nunique():,}")
    att.to_csv(a.out / "attempts.csv", index=False)
    att["port_class"] = (att["dport"] < 1024).map({True: "well-known", False: "high"})
    att.groupby(["day", "port_class"]).size().unstack(fill_value=0).to_csv(a.out / "daily_by_port_class.csv")
    att.groupby(["ipv6.src", "day"]).size().unstack(fill_value=0).to_csv(a.out / "source_by_day.csv")
    att["dport"].value_counts().rename_axis("dport").rename("attempts").to_csv(a.out / "ports.csv")


if __name__ == "__main__":
    main()
