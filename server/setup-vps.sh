#!/usr/bin/env bash
# CS Connect Self-Hosted ID & Relay Server Installer (Ubuntu/Debian)
# Usage:
#   chmod +x setup-vps.sh
#   sudo ./setup-vps.sh connect.yourdomain.com

set -euo pipefail

RELAY_HOST="${1:-}"
if [[ -z "$RELAY_HOST" ]]; then
  echo "Usage: sudo $0 <your-vps-ip-or-domain>"
  echo "Example: sudo $0 connect.yourdomain.com"
  exit 1
fi

echo "==> Installing Docker (if missing)..."
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker
fi

echo "==> Configuring UFW firewall ports (if UFW is active)..."
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 21115/tcp comment "CS Connect NAT type test"
  ufw allow 21116/tcp comment "CS Connect ID registration"
  ufw allow 21116/udp comment "CS Connect ID heartbeat"
  ufw allow 21117/tcp comment "CS Connect Relay"
  ufw allow 21118/tcp comment "CS Connect WebSocket ID"
  ufw allow 21119/tcp comment "CS Connect WebSocket Relay"
fi

echo "==> Writing .env with RELAY_HOST=${RELAY_HOST}..."
echo "RELAY_HOST=${RELAY_HOST}" > .env
mkdir -p ./data

echo "==> Starting CS Connect ID (hbbs) & Relay (hbbr) servers..."
docker compose up -d

echo "==> Waiting for server public key generation..."
for i in {1..15}; do
  if [[ -f ./data/id_ed25519.pub ]]; then
    break
  fi
  sleep 1
done

if [[ -f ./data/id_ed25519.pub ]]; then
  PUB_KEY=$(cat ./data/id_ed25519.pub)
  echo ""
  echo "============================================================"
  echo " CS Connect Server is RUNNING!"
  echo "============================================================"
  echo " ID / Relay Host : ${RELAY_HOST}"
  echo " Public Key      : ${PUB_KEY}"
  echo "============================================================"
  echo " Copy the Public Key above into branding/cs-connect.json"
  echo " and run: python scripts/apply-branding.py"
  echo "============================================================"
else
  echo "WARNING: ./data/id_ed25519.pub not found yet. Check logs with: docker compose logs"
fi
