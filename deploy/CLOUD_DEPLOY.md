# ZetaShield V2.2 — Cloud VPS Production Deployment Runbook

Deploy ZetaShield off localhost onto any **AWS EC2, DigitalOcean Droplet, Azure VM, Hetzner Cloud, or Oracle Cloud Free Tier** Linux server in minutes—with automatic Cloud SAN certificates, randomized 256-bit cluster secrets, 3-bridge network isolation, and SSH-tunneled Cyber-SOC access.

---

## 1. Prerequisites & Cloud Firewall Rules

Ensure your Linux VM has **Docker Engine** (with `docker compose` plugin), **OpenSSL**, and **curl** installed.

Configure your Cloud Provider's **Security Group / Cloud Firewall**:

| Port | Protocol | Exposure | Purpose |
| :--- | :---: | :--- | :--- |
| **22** | TCP | Admin IP / Open | SSH access & encrypted Control Plane tunnel |
| **8443** | TCP | Public / Clients | ZetaShield Zero-Trust mTLS Data Plane ingress |
| **8444** | TCP | **CLOSED externally** | Control Plane & Cyber-SOC Dashboard (`127.0.0.1:8444` only) |
| **9091 / 9092** | TCP | **CLOSED externally** | Isolated backend microservices (`internal: true` Docker bridges) |

> [!IMPORTANT]
> Never expose port `8444`, `9091`, or `9092` directly to `0.0.0.0/0`. In [docker-compose.yml](../docker-compose.yml), port `8444` is bound strictly to `127.0.0.1` and backend services have zero host port mappings.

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
1. Verifies `docker`, `docker compose`, and `openssl`.
2. Creates `.env` (permissions `0600`) with cryptographically random 32-byte hex values (`openssl rand -hex 32`) for `ZS_HMAC_SECRET` and `ZS_ADMIN_TOKEN` (preserving existing secrets if `.env` already exists).
3. Issues the Root CA (`certs/ca.pem`) and workload certs (`frontend-service`, `orders-service`, `payments-service`, plus untrusted `attacker.pem` for remote Test 6).
4. Issues `certs/proxy.pem` with `ZS_EXTRA_SANS="IP:<PUBLIC_IP>[,DNS:<DOMAIN>]"` so strict mTLS hostname/IP verification (`ctx.check_hostname = True`) succeeds over the public internet.
5. Opt-in UFW lockdown (`--configure-ufw`): allows `22/tcp` and `8443/tcp` while explicitly denying `8444`, `9091`, and `9092`.
6. Launches the 3-bridge Docker mesh (`docker compose up --build -d`) and runs `verifyaudit` on the SHA-256 ledger.

---

## 3. Open the Cyber-SOC Console Securely via SSH Tunnel

Because `:8444` listens strictly on loopback inside your VPS, open an encrypted SSH port forward from your laptop:

```bash
ssh -N -L 8444:127.0.0.1:8444 <user>@<VPS_PUBLIC_IP_OR_DOMAIN>
```

Then open **[http://localhost:8444/](http://localhost:8444/)** in your local browser.

Retrieve your randomized admin token on the VPS to unlock Control Plane actions (`Kill-Switch`, `Learning Mode`, and `Interactive Policy Studio`):
```bash
grep ZS_ADMIN_TOKEN .env
```
Paste that token into the **🔑 TOKEN** box in the top header of the SOC Console.

---

## 4. Run Remote Adversarial & Red-Team Tests from Your Laptop

Copy the client certificates (never copy `ca-key.pem`!) from the VPS to your laptop's `certs/` folder:

```bash
scp <user>@<VPS_PUBLIC_IP>:/path/to/Zero-Trust-Micro-Proxy/certs/{ca.pem,frontend-service*,orders-service*,payments-service*,attacker*} ./certs/
```

Run the 7-test adversarial matrix and continuous red-team simulator over the live internet:

```bash
# 7-Test Adversarial Suite against live Cloud VPS
cd mock-apps
ZS_GATEWAY_URL=https://<VPS_PUBLIC_IP_OR_DOMAIN>:8443 python client.py

# Continuous Red-Team Telemetry Simulator (watch pulses live in your SSH-tunneled SOC UI)
python redteam_sim.py --gateway-url https://<VPS_PUBLIC_IP_OR_DOMAIN>:8443 --count 25
```

---

## 5. Cloud Operations: Zero-Downtime Rotation & Policy Updates

### Live Policy Management
* Click **Policies & Discovery** in the SSH-tunneled SOC Console to approve Learning Mode discoveries in 1 click or push raw `policy.yaml` changes (persisted via `:rw` volume mount).
* Or run the CLI remotely through your SSH tunnel:
  ```bash
  ZS_ADMIN_TOKEN="<your-token>" python control-plane/zetashield_ctl.py status
  ZS_ADMIN_TOKEN="<your-token>" python control-plane/zetashield_ctl.py revoke frontend-service
  ```

### Zero-Downtime X.509 Certificate Rotation on VPS
Renew certificates on the VPS without dropping active connections:
```bash
bash certs/issue_cert.sh proxy 90
# ZetaShield's cert-watcher detects the timestamp update and hot-swaps TLSBundle atomically
```
