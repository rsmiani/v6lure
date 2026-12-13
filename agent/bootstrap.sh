#!/usr/bin/env bash
# v6lure instance bootstrap (GCE startup-script). Idempotent: safe on every boot.
#
# Port layout (IPv6 = honeypot side, IPv4 = management side):
#   real sshd ........ 2222/tcp  (reachable over IPv4 from management_ipv4 only, via firewall)
#   Cowrie SSH ....... [::]:22022  <- ip6tables redirect from 22
#   Cowrie Telnet .... [::]:22023  <- ip6tables redirect from 23
#   Web honeypot ..... [::]:28080  <- 80,   [::]:28443 <- 443
set -euo pipefail
exec > >(tee -a /var/log/v6lure-bootstrap.log) 2>&1

MD=http://metadata.google.internal/computeMetadata/v1/instance/attributes
md() { curl -fs -H 'Metadata-Flavor: Google' "$MD/$1" || true; }
REPO="$(md v6lure-repo)"; REPO="${REPO:-https://github.com/rsmiani/v6lure}"
ROOT=/opt/v6lure
LOG=/var/log/v6lure

if [ ! -f /etc/v6lure.bootstrapped ]; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get remove --purge -y man-db || true            # slows apt on small VMs
  apt-get update -y
  apt-get install -y git python3 python3-venv python3-dnspython python3-requests \
      tcpdump iptables jq openssl authbind libssl-dev libffi-dev build-essential
  # management sshd on 2222 only
  sed -i 's/^#\?Port .*/Port 2222/' /etc/ssh/sshd_config
  systemctl restart ssh || systemctl restart sshd
  # Cowrie (unprivileged user)
  id cowrie >/dev/null 2>&1 || adduser --disabled-password --gecos "" cowrie
  sudo -u cowrie git clone --depth 1 https://github.com/cowrie/cowrie /home/cowrie/cowrie
  sudo -u cowrie bash -c 'cd /home/cowrie/cowrie && python3 -m venv cowrie-env && \
      cowrie-env/bin/pip install -q --upgrade pip && cowrie-env/bin/pip install -q -e .'
  touch /etc/v6lure.bootstrapped
fi

[ -d "$ROOT/.git" ] || git clone --depth 1 "$REPO" "$ROOT"
install -d -m 0755 "$LOG"
install -o cowrie -m 0644 "$ROOT/agent/cowrie/cowrie.cfg" /home/cowrie/cowrie/etc/cowrie.cfg

# Self-signed certificate for the HTTPS honeypot (generic subject, no identifying data)
if [ ! -f "$ROOT/agent/services/cert.pem" ]; then
  openssl req -x509 -nodes -newkey rsa:2048 -days 365 -subj "/CN=localhost" \
      -keyout "$ROOT/agent/services/key.pem" -out "$ROOT/agent/services/cert.pem"
fi

# IPv6-only redirects into unprivileged honeypot ports (rules are not persistent: re-applied on boot)
redir() { ip6tables -t nat -C PREROUTING -p tcp --dport "$1" -j REDIRECT --to-port "$2" 2>/dev/null \
          || ip6tables -t nat -A PREROUTING -p tcp --dport "$1" -j REDIRECT --to-port "$2"; }
redir 22 22022; redir 23 22023; redir 80 28080; redir 443 28443

install -m 0755 "$ROOT/agent/v6lure-agent" /usr/local/bin/v6lure-agent
echo "bootstrap done; start with: sudo v6lure-agent start"
