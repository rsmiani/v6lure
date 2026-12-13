"""Builders for the gcloud commands that provision and operate a v6lure experiment.

Every function returns a list of argv lists. Nothing is executed here, which keeps
the provisioning logic testable and lets ``v6lure --dry-run`` print the exact plan.
"""
from __future__ import annotations

import random

from .config import Config

Cmd = list[str]


def network_cmds(cfg: Config, seed: int | None = None) -> list[Cmd]:
    rng = random.Random(seed)
    cmds: list[Cmd] = [[
        "gcloud", "compute", "networks", "create", cfg.network,
        "--subnet-mode=custom", "--bgp-routing-mode=regional", f"--project={cfg.project}",
    ]]
    # One subnet per (region, group): each instance gets its own external IPv6 /64.
    octets = rng.sample(range(256), len(cfg.regions) * len(cfg.groups))
    k = 0
    for region in cfg.regions:
        for g in cfg.groups:
            cmds.append([
                "gcloud", "compute", "networks", "subnets", "create", cfg.subnet(region, g.name),
                f"--network={cfg.network}", f"--region={region}",
                f"--range=10.{octets[k]}.0.0/20",  # IPv4 range is internal only
                "--stack-type=IPV4_IPV6", "--ipv6-access-type=EXTERNAL", f"--project={cfg.project}",
            ])
            k += 1
    return cmds


def firewall_cmds(cfg: Config) -> list[Cmd]:
    """IPv6: everything open (the honeypot must be reachable). IPv4: management only."""
    return [
        ["gcloud", "compute", "firewall-rules", "create", f"{cfg.network}-allow-ipv6-all",
         f"--network={cfg.network}", "--direction=INGRESS", "--action=ALLOW",
         "--rules=tcp,udp,58", "--source-ranges=::/0", "--priority=1000", "--enable-logging",
         f"--project={cfg.project}"],
        ["gcloud", "compute", "firewall-rules", "create", f"{cfg.network}-allow-ipv4-mgmt",
         f"--network={cfg.network}", "--direction=INGRESS", "--action=ALLOW",
         "--rules=tcp:2222", f"--source-ranges={','.join(cfg.management_ipv4)}", "--priority=1000",
         f"--project={cfg.project}"],
    ]


def instance_cmds(cfg: Config) -> list[Cmd]:
    cmds = []
    for name, zone, role in cfg.instances:
        region = zone.rsplit("-", 1)[0]
        group = name[len(region) + 1:].rsplit("-", 1)[0]
        cmds.append([
            "gcloud", "compute", "instances", "create", name, f"--zone={zone}",
            f"--machine-type={cfg.machine_type}", f"--image-family={cfg.image_family}",
            f"--image-project={cfg.image_project}", f"--boot-disk-size={cfg.disk_gb}GB",
            f"--subnet={cfg.subnet(region, group)}", "--stack-type=IPV4_IPV6",
            # Role and schedule travel as metadata: the on-instance agent reads them,
            # instead of parsing the hostname as the original prototype did.
            f"--metadata=v6lure-role={role},v6lure-runs-per-day={cfg.disclosure_runs_per_day},"
            f"v6lure-services={'+'.join(cfg.services)},v6lure-repo={cfg.repo_url}",
            "--metadata-from-file=startup-script=agent/bootstrap.sh",
            f"--labels=v6lure=true,v6lure-role={role}", f"--project={cfg.project}",
        ])
    return cmds


def lifecycle_cmds(cfg: Config, action: str) -> list[Cmd]:
    """suspend | resume | delete every instance (instances are pre-created and kept suspended)."""
    if action not in {"suspend", "resume", "delete"}:
        raise ValueError(action)
    extra = ["--quiet"] if action == "delete" else []
    return [["gcloud", "compute", "instances", action, name, f"--zone={zone}",
             f"--project={cfg.project}", *extra] for name, zone, _ in cfg.instances]


def ssh_cmd(cfg: Config, name: str, zone: str, remote: str) -> Cmd:
    return ["gcloud", "compute", "ssh", name, f"--zone={zone}", f"--project={cfg.project}",
            "--ssh-flag=-p 2222", f"--command={remote}"]


def agent_cmds(cfg: Config, action: str) -> list[Cmd]:
    """start | stop | status of the on-instance agent (honeypots + disclosure schedule)."""
    if action not in {"start", "stop", "status"}:
        raise ValueError(action)
    return [ssh_cmd(cfg, n, z, f"sudo /usr/local/bin/v6lure-agent {action}") for n, z, _ in cfg.instances]


def collect_cmds(cfg: Config, dest: str) -> list[Cmd]:
    return [["gcloud", "compute", "scp", "--recurse", f"--zone={z}", f"--project={cfg.project}",
             "--scp-flag=-P 2222", f"{n}:/var/log/v6lure", f"{dest}/{n}/"] for n, z, _ in cfg.instances]


def address_cmd(cfg: Config, name: str, zone: str) -> Cmd:
    return ["gcloud", "compute", "instances", "describe", name, f"--zone={zone}",
            f"--project={cfg.project}",
            "--format=value(networkInterfaces[0].ipv6AccessConfigs[0].externalIpv6)"]
