#!/usr/bin/env python3
"""Reproduce the paper's figures from the CSVs written by pcap_to_attempts.py.

    plots.py --results results/ --out figs/ [--stop-date 2024-08-22]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as md  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

plt.rcParams.update({"font.size": 8, "font.family": "serif", "pdf.fonttype": 42})


def daily(res: Path, out: Path, stop: str | None):
    d = pd.read_csv(res / "daily_by_port_class.csv", parse_dates=["day"]).set_index("day")
    fig, ax = plt.subplots(figsize=(3.45, 1.75))
    ax.bar(d.index, d.sum(axis=1), color="#c9d6e8", width=0.85, label="Total")
    ax.plot(d.index, d.get("high", 0), color="#d95f02", lw=1.2, label="Ports ≥1024")
    ax.plot(d.index, d.get("well-known", 0), color="#1b4f8a", lw=1.2, label="Ports <1024")
    if stop:
        ax.axvline(pd.Timestamp(stop), color="k", ls="--", lw=0.7)
    ax.set_ylabel("Unique attempts/day")
    ax.xaxis.set_major_formatter(md.DateFormatter("%b %d"))
    ax.legend(frameon=False, fontsize=6.5)
    fig.tight_layout(pad=0.2)
    fig.savefig(out / "daily_attempts.pdf")


def heatmap(res: Path, out: Path):
    m = pd.read_csv(res / "source_by_day.csv", index_col=0)
    m = m.loc[m.idxmax(axis=1).sort_values().index]  # order sources by peak day
    fig, ax = plt.subplots(figsize=(3.45, 2.0))
    im = ax.imshow(m.values, aspect="auto", origin="lower", cmap="viridis", interpolation="nearest")
    ax.set_ylabel("Source IPv6 address (index)")
    ax.set_xlabel("Day of experiment")
    fig.colorbar(im, ax=ax, pad=0.02).set_label("Attempts/day")
    fig.tight_layout(pad=0.2)
    fig.savefig(out / "heatmap_sources.pdf")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", type=Path, default=Path("results"))
    ap.add_argument("--out", type=Path, default=Path("figs"))
    ap.add_argument("--stop-date")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    daily(a.results, a.out, a.stop_date)
    heatmap(a.results, a.out)
