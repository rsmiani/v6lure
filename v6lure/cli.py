"""v6lure command-line interface.

    v6lure plan      -c exp.yaml            # print every gcloud command, run nothing
    v6lure deploy    -c exp.yaml            # network, subnets, firewall, instances
    v6lure suspend   -c exp.yaml            # keep instances parked until the start date
    v6lure resume    -c exp.yaml
    v6lure history   -c exp.yaml            # address-history check of assigned IPv6 addresses
    v6lure history   2001:db8::1 ...        # ... or of explicit addresses
    v6lure agent     -c exp.yaml start|stop|status
    v6lure collect   -c exp.yaml -o data/
    v6lure destroy   -c exp.yaml
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys

from . import __version__, gcp
from .config import load


def _run(cmds, dry: bool) -> int:
    rc = 0
    for c in cmds:
        print("$", shlex.join(c), flush=True)
        if not dry:
            rc |= subprocess.call(c)
    return rc


def _addresses(cfg) -> dict[str, str]:
    out = {}
    for name, zone, _ in cfg.instances:
        r = subprocess.run(gcp.address_cmd(cfg, name, zone), capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            out[name] = r.stdout.strip()
    return out


def cmd_history(args) -> int:
    from .history import check
    targets: dict[str, str] = {}
    if args.config:
        targets.update(_addresses(load(args.config)))
    targets.update({a: a for a in args.addresses})
    if not targets:
        print("no addresses to check", file=sys.stderr)
        return 2
    tainted = 0
    report = []
    for label, addr in targets.items():
        fp = check(addr)
        tainted += fp.tainted
        flag = "TAINTED" if fp.tainted else "clean"
        print(f"{flag:8} {label:40} {addr}  ct={len(fp.ct_entries)} shodan={'y' if fp.shodan else 'n'} "
              f"censys={'y' if fp.censys else 'n'}{'  (errors: ' + '; '.join(fp.errors) + ')' if fp.errors else ''}")
        report.append({"label": label, **fp.__dict__, "tainted": fp.tainted})
    if args.json:
        with open(args.json, "w") as f:
            json.dump(report, f, indent=2, default=str)
    if tainted:
        print(f"\n{tainted} address(es) have a public footprint. Recreate those instances "
              "(new subnet) before starting the experiment.", file=sys.stderr)
    return 1 if tainted else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="v6lure", description="IPv6-only cloud honeypots for address-disclosure experiments")
    p.add_argument("--version", action="version", version=f"v6lure {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def add(name, help_, cfg_required=True):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("-c", "--config", required=cfg_required)
        sp.add_argument("-n", "--dry-run", action="store_true", help="print commands without executing")
        return sp

    add("plan", "print the full provisioning plan")
    add("deploy", "create network, subnets, firewall rules and instances")
    add("suspend", "suspend all instances")
    add("resume", "resume all instances")
    add("destroy", "delete all instances")
    a = add("agent", "control the on-instance agent")
    a.add_argument("action", choices=["start", "stop", "status"])
    c = add("collect", "download logs and pcaps")
    c.add_argument("-o", "--out", default="data")
    h = add("history", "check public footprint of IPv6 addresses", cfg_required=False)
    h.add_argument("addresses", nargs="*")
    h.add_argument("--json", help="write full report to this file")

    args = p.parse_args(argv)
    if args.cmd == "history":
        return cmd_history(args)
    cfg = load(args.config)
    if args.cmd in ("plan", "deploy"):
        plan = gcp.network_cmds(cfg) + gcp.firewall_cmds(cfg) + gcp.instance_cmds(cfg)
        return _run(plan, dry=args.dry_run or args.cmd == "plan")
    if args.cmd in ("suspend", "resume"):
        return _run(gcp.lifecycle_cmds(cfg, args.cmd), args.dry_run)
    if args.cmd == "destroy":
        return _run(gcp.lifecycle_cmds(cfg, "delete"), args.dry_run)
    if args.cmd == "agent":
        return _run(gcp.agent_cmds(cfg, args.action), args.dry_run)
    if args.cmd == "collect":
        return _run(gcp.collect_cmds(cfg, args.out), args.dry_run)
    return 2


if __name__ == "__main__":
    sys.exit(main())
