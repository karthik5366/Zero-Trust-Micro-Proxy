#!/usr/bin/env bash
# deploy/vps_setup.sh — ZetaShield V2.3 1-Command Linux Cloud VPS Bootstrapper
# Idempotently configures secrets, cloud SAN x509 certificates, UFW firewall (opt-in),
# builds the 4-container Docker mesh (gateway, ca-server, orders, payments), and verifies health.
set -euo pipefail

usage() {
  cat <<'EOF'
ZetaShield V2.3 Enterprise Cloud VPS Production Bootstrapper

Usage:
  bash deploy/vps_setup.sh [options]

Options:
  --ip <PUBLIC_IP>     Public IPv4/IPv6 of the VPS (auto-detected via api.ipify.org if omitted)
  --domain <DOMAIN>    Optional public DNS hostname to embed in proxy.pem SANs
  --configure-ufw      Opt-in: configure ufw to allow 22/tcp & 8443/tcp and deny 8444, 8445, 9091, 9092
  -h, --help           Show this help message
EOF
}

PUBLIC_IP=""
DOMAIN=""
CONFIGURE_UFW=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ip)
      PUBLIC_IP="${2:-}"
      shift 2
      ;;
    --domain)
      DOMAIN="${2:-}"
      shift 2
      ;;
    --configure-ufw)
      CONFIGURE_UFW=true
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[ERROR] Unknown option: $1" >&2
      usage
      exit 1
      ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

echo "======================================================================"
echo "  ZetaShield V2.3 Enterprise — Cloud VPS Bootstrapper"
echo "======================================================================"

# 1. Prerequisite checks
for bin in docker openssl curl; do
  if ! command -v "$bin" >/dev/null 2>&1; then
    echo "[ERROR] Missing required command: $bin" >&2
    exit 1
  fi
done
if ! docker compose version >/dev/null 2>&1; then
  echo "[ERROR] 'docker compose' plugin is required but not installed." >&2
  exit 1
fi

# 2. Public IP resolution & SAN calculation
if [[ -z "$PUBLIC_IP" ]]; then
  echo "[1/5] Detecting public IP address..."
  PUBLIC_IP="$(curl -fsSL --max-time 6 https://api.ipify.org || true)"
  if [[ -z "$PUBLIC_IP" ]]; then
    echo "[ERROR] Could not auto-detect public IP. Re-run with --ip <PUBLIC_IP>." >&2
    exit 1
  fi
fi

EXTRA_SANS="IP:${PUBLIC_IP}"
if [[ -n "$DOMAIN" ]]; then
  EXTRA_SANS="${EXTRA_SANS},DNS:${DOMAIN}"
fi
echo "      Public IP    : ${PUBLIC_IP}"
[[ -n "$DOMAIN" ]] && echo "      Domain       : ${DOMAIN}"
echo "      ZS_EXTRA_SANS: ${EXTRA_SANS}"

# 3. Cryptographic cluster secrets in .env (never overwritten if already created)
echo "[2/5] Configuring cluster secrets (.env)..."
if [[ ! -f .env ]]; then
  HMAC_SECRET="$(openssl rand -hex 32)"
  ADMIN_TOKEN="$(openssl rand -hex 32)"
  cat > .env <<EOF
ZS_HMAC_SECRET=${HMAC_SECRET}
ZS_ADMIN_TOKEN=${ADMIN_TOKEN}
ZS_EXTRA_SANS=${EXTRA_SANS}
ZS_DEFAULT_RATE_LIMIT=5000
ZS_DEFAULT_BURST=1000
ZS_GATEWAY_URL=https://${PUBLIC_IP}:8443
ZS_CONTROL_URL=http://127.0.0.1:8444
ZS_CA_URL=http://127.0.0.1:8445
EOF
  chmod 600 .env
  echo "      Generated randomized 256-bit secrets in .env (chmod 600)."
else
  chmod 600 .env || true
  echo "      Existing .env detected; preserving existing secrets."
fi

# 4. Issue CA + mTLS workload certificates + cloud-valid proxy.pem + attacker test cert
echo "[3/5] Issuing mTLS PKI certificates with Cloud SANs..."
export MSYS_NO_PATHCONV=1
export ZS_EXTRA_SANS="$EXTRA_SANS"

if [[ ! -f certs/ca.pem || ! -f certs/ca-key.pem ]]; then
  bash certs/generate_ca.sh
else
  echo "      Root CA already present (certs/ca.pem); keeping existing CA."
fi

for svc in frontend-service orders-service payments-service proxy; do
  bash certs/issue_cert.sh "$svc" 90
done

# Generate untrusted self-signed cert for remote Test 6 verification
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout certs/attacker-key.pem \
  -out certs/attacker.pem \
  -days 30 \
  -subj "/CN=frontend-service" \
  -addext "subjectAltName=URI:spiffe://zetashield.local/ns/default/sa/frontend-service" \
  >/dev/null 2>&1
echo "      Issued workload certificates + untrusted attacker.pem for Test 6."

# 5. Optional opt-in UFW firewall hardening
if [[ "$CONFIGURE_UFW" == "true" ]]; then
  echo "[4/5] Applying opt-in UFW firewall rules..."
  if command -v ufw >/dev/null 2>&1; then
    ufw allow 22/tcp comment 'SSH administration'
    ufw allow 8443/tcp comment 'ZetaShield mTLS Zero-Trust Ingress'
    ufw deny 8444/tcp comment 'Block external access to Control Plane'
    ufw deny 8445/tcp comment 'Block external access to Micro-CA Server'
    ufw deny 9091/tcp comment 'Block direct orders backend port'
    ufw deny 9092/tcp comment 'Block direct payments backend port'
    ufw --force enable
    ufw status verbose
  else
    echo "      [WARN] ufw not found; ensure Cloud Security Group allows ONLY 22/tcp and 8443/tcp."
  fi
else
  echo "[4/5] Skipping UFW (--configure-ufw not set). Verify your Cloud Security Group allows ONLY 22 & 8443."
fi

# 6. Build and boot 4-container Docker mesh + verify Gateway ledger & Micro-CA health
echo "[5/5] Starting ZetaShield 4-Container Enterprise Mesh (gateway, ca-server, orders, payments)..."
docker compose up --build -d
sleep 2
docker exec zeta-gateway /app/verifyaudit -file /app/logs/audit.log.jsonl || true
echo -n "      Micro-CA Health (127.0.0.1:8445): "
curl -fsS --max-time 4 http://127.0.0.1:8445/ca/v1/health || echo "[WARN] Micro-CA health check pending"
echo ""

SSH_USER="${SUDO_USER:-${USER:-ubuntu}}"
TARGET_HOST="${DOMAIN:-$PUBLIC_IP}"

echo ""
echo "======================================================================"
echo "  ✅ ZetaShield V2.3 Enterprise is LIVE on ${TARGET_HOST}:8443"
echo "======================================================================"
echo ""
echo "1. Open Cyber-SOC Console & Micro-CA PKI Studio securely via SSH tunnel:"
echo "   ssh -N -L 8444:127.0.0.1:8444 -L 8445:127.0.0.1:8445 ${SSH_USER}@${TARGET_HOST}"
echo "   -> Open http://localhost:8444/ in your local browser (PKI panel uses /api/v1/ca/*)."
echo "   -> Retrieve your Control Plane Admin Token on the VPS via:"
echo "      grep ZS_ADMIN_TOKEN .env"
echo ""
echo "2. Zero-Key-Transfer Workload Onboarding (through SSH tunnel or Cyber-SOC UI):"
echo "   ZS_ADMIN_TOKEN=<token> python control-plane/zetashield_ctl.py mint-token my-remote-svc"
echo "   python control-plane/enroll.py --token <JOIN_TOKEN> --ca-url http://127.0.0.1:8445 --out ./certs --name my-remote-svc"
echo ""
echo "3. Run Remote 6-Pillar Master Verification from your laptop over the internet:"
echo "   ZS_GATEWAY_URL=https://${TARGET_HOST}:8443 python scripts/verify_enterprise.py --skip-docker"
echo "======================================================================"
