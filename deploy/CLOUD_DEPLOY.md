# ZetaShield V2.3 — Cloud VPS Production Deployment Runbook

Deploy ZetaShield off localhost onto any **AWS EC2, DigitalOcean Droplet, Azure VM, Hetzner Cloud, or Oracle Cloud Free Tier** Linux server in minutes—featuring a **4-container isolated mesh** (`zeta-gateway`, `zeta-ca`, `zeta-orders`, `zeta-payments`), automatic Cloud SAN certificates, randomized 256-bit cluster secrets, and zero-key-transfer remote SVID enrollment.

---

## 1. Prerequisites & Cloud Firewall Rules

Ensure your Linux VM has **Docker Engine** (with `docker compose` plugin), **OpenSSL**, and **curl** installed.

Configure your Cloud Provider's **Security Group / Cloud Firewall**:

| Port | Protocol | Exposure | Purpose |
| :--- | :---: | :--- | :--- |
| **22** | TCP | Admin IP / Open | SSH administration & encrypted Control/CA tunnel |
| **8443** | TCP | Public / Clients | ZetaShield Zero-Trust mTLS Data Plane ingress |
| **8444** | TCP | **CLOSED externally** | Control Plane & Cyber-SOC Console (`127.0.0.1:8444` only) |
| **8445** | TCP | **CLOSED externally** | Micro-CA & Workload Attestation Server (`127.0.0.1:8445` only) |
| **9091 / 9092** | TCP | **CLOSED externally** | Isolated backend microservices (`internal: true` Docker bridges) |

> [!IMPORTANT]
> Never expose ports `8444`, `8445`, `9091`, or `9092` directly to `0.0.0.0/0`. In [docker-compose.yml](../docker-compose.yml), ports `8444` and `8445` bind strictly to `127.0.0.1` and backend services expose zero host ports.

---

## 2. One-Command Cloud VPS Bootstrap

SSH into your Cloud VPS, clone the repository, and run `deploy/vps_setup.sh`:

```bash
git clone https://github.com/karthik5366/Zero-Trust-Micro-Proxy.git
cd Zero-Trust-Micro-Proxy

# Option A: Auto-detect public IP
bash deploy/vps_setup.sh --configure-ufw

# Option B: Explicit Public IP and/or custom DNS domain
bash deploy/vps_setup.sh --ip 203.0.113.10 --domain gateway.example.com --configure-ufw
```

### What `vps_setup.sh` Automates
1. Verifies `docker`, `docker compose`, `openssl`, and `curl`.
2. Creates `.env` (permissions `0600`) with cryptographically random 32-byte hex values (`openssl rand -hex 32`) for `ZS_HMAC_SECRET` and `ZS_ADMIN_TOKEN` (preserving existing secrets on re-runs).
3. Issues Root CA (`certs/ca.pem`), baseline workload certs, `proxy.pem` with `ZS_EXTRA_SANS="IP:<PUBLIC_IP>[,DNS:<DOMAIN>]"`, and untrusted Test 6 `attacker.pem`.
4. Opt-in UFW lockdown (`--configure-ufw`): allows `22/tcp` and `8443/tcp` while explicitly denying `8444`, `8445`, `9091`, and `9092`.
5. Launches all 4 containers (`docker compose up --build -d`), runs `verifyaudit`, and verifies `zeta-ca` health at `http://127.0.0.1:8445/ca/v1/health`.

---

## 3. Open Cyber-SOC & Micro-CA Console via SSH Tunnel

Forward Control Plane (`:8444`) and Micro-CA (`:8445`) securely over SSH from your laptop:

```bash
ssh -N -L 8444:127.0.0.1:8444 -L 8445:127.0.0.1:8445 <user>@<VPS_PUBLIC_IP_OR_DOMAIN>
```

* Open **[http://localhost:8444/](http://localhost:8444/)** in your local browser.
* Paste the randomized admin token from `.env` (`grep ZS_ADMIN_TOKEN .env` on the VPS) into the header **🔑 TOKEN** box.
* *(Note: Clicking **🔐 PKI & Attestation** inside the SOC UI proxies through `:8444` (`/api/v1/ca/*`), so even a single `:8444` tunnel supports minting tokens in the browser!)*

---

## 4. Zero-Key-Transfer Remote Workload Enrollment (`mint-token` + `enroll.py`)

In production, private keys must never be copied across machines. With `zeta-ca` running behind your SSH tunnel:

1. **Mint a single-use Bootstrap Join Token** (either in the Cyber-SOC **🔐 PKI & Attestation** modal or CLI):
   ```bash
   ZS_ADMIN_TOKEN="<your-token>" python control-plane/zetashield_ctl.py mint-token remote-client --ttl-hours 24
   ```
2. **Generate Private Key Locally & Enroll Over the Network** on your remote laptop/VM:
   ```bash
   python control-plane/enroll.py \
     --token zs_join_<64-hex> \
     --ca-url http://127.0.0.1:8445 \
     --out ./certs \
     --name remote-client
   ```
   `remote-client-key.pem` never leaves the client machine—only the CSR crosses the wire!

---

## 5. Run Remote Verification Over the Live Internet

After copying the baseline test client certs (`ca.pem`, `frontend-service*`, `orders-service*`, `payments-service*`, `attacker*` — never `ca-key.pem`!) or enrolling workloads:

```bash
# Run the 6-Pillar Enterprise Verifier remotely against your Cloud VPS
ZS_ADMIN_TOKEN="<your-token>" \
ZS_GATEWAY_URL=https://<VPS_PUBLIC_IP_OR_DOMAIN>:8443 \
python scripts/verify_enterprise.py --skip-docker

# Continuous Red-Team Telemetry Simulator
python mock-apps/redteam_sim.py --gateway-url https://<VPS_PUBLIC_IP_OR_DOMAIN>:8443 --count 25
```
