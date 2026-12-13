import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agent" / "disclosure"))

from v6lure import cli, gcp  # noqa: E402
from v6lure.config import load  # noqa: E402

EXAMPLE = ROOT / "config" / "example.yaml"


def test_example_config_loads():
    cfg = load(EXAMPLE)
    assert len(cfg.instances) == 20  # 5 regions x 4 groups, as in Exp. B
    roles = {r for _, _, r in cfg.instances}
    assert roles == {"control", "crawler", "dns", "peer"}


def test_rejects_open_ipv4_management(tmp_path):
    bad = EXAMPLE.read_text().replace('["203.0.113.10/32"]', '["0.0.0.0/0"]')
    p = tmp_path / "bad.yaml"
    p.write_text(bad)
    with pytest.raises(ValueError, match="too broad"):
        load(p)


def test_requires_control_group(tmp_path):
    txt = EXAMPLE.read_text().replace("  - {name: control, role: control}\n", "")
    p = tmp_path / "noctl.yaml"
    p.write_text(txt)
    with pytest.raises(ValueError, match="control"):
        load(p)


def test_firewall_keeps_ipv4_closed():
    cfg = load(EXAMPLE)
    v4 = [c for c in gcp.firewall_cmds(cfg) if "mgmt" in c[4]][0]
    assert "--source-ranges=203.0.113.10/32" in v4 and "--rules=tcp:2222" in v4


def test_instances_carry_role_metadata():
    cfg = load(EXAMPLE)
    for cmd in gcp.instance_cmds(cfg):
        meta = [a for a in cmd if a.startswith("--metadata=")][0]
        assert "v6lure-role=" in meta and "v6lure-repo=" in meta


def test_plan_is_dry(capsys):
    assert cli.main(["plan", "-c", str(EXAMPLE)]) == 0
    out = capsys.readouterr().out
    assert out.count("instances create") == 20


def test_common_helpers():
    from common import is_ipv6
    assert is_ipv6("2001:db8::1") and not is_ipv6("192.0.2.1") and not is_ipv6("example.com")


def test_resolver_list_is_ipv6_only():
    from common import is_ipv6
    lines = [l.strip() for l in open(ROOT / "agent/data/ipv6_resolvers.txt") if l.strip() and not l.startswith("#")]
    assert lines and all(is_ipv6(l) for l in lines)


def _ipv6_loopback():
    try:
        s = socket.socket(socket.AF_INET6)
        s.bind(("::1", 0))
        s.close()
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _ipv6_loopback(), reason="no IPv6 loopback")
def test_web_honeypot_logs_get_and_post(tmp_path):
    log = tmp_path / "web.jsonl"
    s = socket.socket(socket.AF_INET6)
    s.bind(("::1", 0))
    port = s.getsockname()[1]
    s.close()
    p = subprocess.Popen([sys.executable, str(ROOT / "agent/services/web_honeypot.py"),
                          "--log", str(log), "--bind", "::1", "--http-port", str(port)])
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://[::1]:{port}/", timeout=1).read()
                break
            except OSError:
                time.sleep(0.1)
        req = urllib.request.Request(f"http://[::1]:{port}/login", data=b"username=root&password=toor")
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=2)
        assert e.value.code == 401
        recs = [json.loads(l) for l in log.read_text().splitlines()]
        assert recs[0]["method"] == "GET" and recs[0]["src_ip"] == "::1"
        assert recs[-1]["method"] == "POST" and recs[-1]["username"] == "root" and recs[-1]["password"] == "toor"
    finally:
        p.terminate()
