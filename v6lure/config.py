"""Experiment configuration (YAML) for v6lure deployments."""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROLES = ("control", "crawler", "dns", "peer", "search-engines", "forums")


@dataclass
class Group:
    """One experimental group: a disclosure role replicated in every region."""

    name: str
    role: str
    replicas: int = 1

    def __post_init__(self) -> None:
        if self.role not in ROLES:
            raise ValueError(f"group '{self.name}': unknown role '{self.role}' (valid: {', '.join(ROLES)})")
        if self.replicas < 1:
            raise ValueError(f"group '{self.name}': replicas must be >= 1")


@dataclass
class Config:
    project: str
    regions: list[str]
    groups: list[Group]
    management_ipv4: list[str]
    network: str = "v6lure-net"
    machine_type: str = "e2-small"
    image_family: str = "debian-12"
    image_project: str = "debian-cloud"
    disk_gb: int = 40
    zone_suffix: str = "a"
    repo_url: str = "https://github.com/rsmiani/v6lure"
    disclosure_runs_per_day: int = 2
    services: list[str] = field(default_factory=lambda: ["cowrie", "web", "pcap"])

    @property
    def instances(self) -> list[tuple[str, str, str]]:
        """(instance name, zone, role) for every instance of the experiment."""
        out = []
        for region in self.regions:
            for g in self.groups:
                for i in range(g.replicas):
                    out.append((f"{region}-{g.name}-{i}", f"{region}-{self.zone_suffix}", g.role))
        return out

    def subnet(self, region: str, group: str) -> str:
        return f"{self.network}-{region}-{group}"


def load(path: str | Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text())
    groups = [Group(**g) for g in raw.pop("groups")]
    mgmt = raw.get("management_ipv4") or []
    if not mgmt:
        raise ValueError("management_ipv4 must list at least one IPv4 address/prefix allowed to manage instances")
    for m in mgmt:
        net = ipaddress.ip_network(m, strict=False)
        if net.version != 4:
            raise ValueError(f"management_ipv4 entry {m} is not IPv4")
        if net.prefixlen < 24:
            raise ValueError(f"management_ipv4 entry {m} is too broad; honeypots must not be reachable over IPv4")
    if not any(g.role == "control" for g in groups):
        raise ValueError("at least one group with role 'control' is required (see docs/lessons.md, L2)")
    return Config(groups=groups, **raw)
