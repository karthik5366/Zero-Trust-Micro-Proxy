# ZetaShield V2.2 Enterprise — Zero-Trust Micro-Segmentation Gateway

[![CI](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml)

An enterprise-grade, identity-aware **Layer-7 Zero-Trust micro-segmentation forward proxy** built in pure Go (`net/http`, `crypto/tls`, `sync/atomic`). ZetaShield enforces mutual TLS (mTLS) with SPIFFE cryptographic identities, deny-by-default PBAC authorization, 3-bridge Linux kernel network isolation, Hop-2 HMAC-SHA256 backend authentication, tamper-evident SHA-256 audit logging, and real-time Cyber-SOC governance.

---

## Core Enterprise Capabilities

* **Strict Mutual TLS & SPIFFE SAN Extraction:** Rejects unauthenticated or untrusted certificates directly during the TLS handshake via `GetConfigForClient` and logs intercepted handshake failures (`status 495 TLS_REJECT`). Extracts unforgeable caller identity from X.509 URI SANs (`spiffe://zetashield.local/ns/default/sa/<service>`).
* **Lock-Free Atomic Policy Snapshots:** Reads immutable configuration pointers (`sync/atomic.Pointer[GatewaySnapshot]`) with zero mutex contention across concurrent workers, while hot-swapping updated rules atomically in microseconds.
* **3-Bridge Kernel Network Isolation + Hop-2 HMAC Proof:** Isolates upstream ingress from private backend Docker bridges (`zeta-ingress-net`, `zeta-orders-net`, `zeta-payments-net`) with **zero exposed backend ports**. Every proxied call carries an `X-ZetaShield-Signature` HMAC-SHA256 header verified by backends—blocking direct bypass attempts with `401 Unauthorized`.
* **Layer-7 Hardening & Token-Bucket Rate Limiting:** Rejects path traversal exploits (`..`, `\`, `%2e%2e`, `\x00`) at segment boundaries (`400 Bad Request`) and enforces per-identity thread-safe token buckets (`429 Too Many Requests`).
* **Tamper-Evident SHA-256 Audit Ledger:** Non-blocking asynchronous logger chains every decision into an immutable Merkle-style SHA-256 hash chain persisted to `audit.log.jsonl` (resuming seamlessly across restarts), verifiable via `/app/verifyaudit`.
* **Loopback-Isolated Control Plane (`:8444`) & 1-Click Kill-Switch:** Authenticated with `X-ZetaShield-Admin-Token`, supporting sub-millisecond RAM identity revocation (`/api/v1/revoke`), Learning / Shadow Mode (`SHADOW_DENY` discovery), and atomic zero-downtime X.509 certificate rotation.
* **Interactive Cyber-SOC Console & Policy Studio:** Live dark-mode SOC console with animated SVG Cyber-Mesh topology, Server-Sent Events (SSE) ledger streaming, Click-to-Inspect Cryptographic Forensic Modal, and a 2-tab Interactive Policy Studio (**1-Click Rule Promotion** via `POST /api/v1/policy/approve` & **Live `policy.yaml` Editor** via `POST /api/v1/policy`).

---

## Architecture (V2.2 3-Bridge Mesh)

```text
  WORKLOADS / ADVERSARIES                 ZETASHIELD GATEWAY                       ISOLATED BRIDGES
                                     ┌──────────────────────────────┐
  frontend-service ──mTLS──┐         │  Data Plane (:8443 Public)   │             ┌──▶ orders-api   :9091
  orders-service   ──mTLS──┼────────▶│  • GetConfigForClient mTLS   │─[orders-net]┤    (HMAC Verified)
  payments-service ──mTLS──┘         │  • Lock-Free Atomic Policy   │             │    (No Host Ports)
  attacker (no/forged cert)──✗ 495 ─▶│  • L7 Guard + Rate Limiter   │─[pay-net]───┼──▶ payments-api :9092
                                     │  • Hop-2 HMAC-SHA256 Signer  │             │    (HMAC Verified)
                                     ├──────────────────────────────┤             └──▶ dead-host    :9099
  SOC Browser / CLI                  │  Control Plane (:8444 Loop)  │                  (503 Fail-Closed)
  http://127.0.0.1:8444 ────────────▶│  • Admin Token Auth APIs     │
  (or SSH Tunnel on Cloud VPS)       │  • Policy Studio & SSE Feed  │
                                     │  • SHA-256 Hash-Chain Ledger │
                                     └──────────────────────────────┘
```

---

## Performance Benchmarks

Measured locally using [cmd/loadtest/main.go](data-plane-proxy/cmd/loadtest/main.go) comparing direct HTTP calls to the multi-threaded `orders-api` backend against full mTLS Zero-Trust enforcement (mTLS + SPIFFE SAN extraction + atomic PBAC + token-bucket + Hop-2 HMAC signing + SHA-256 audit queuing).

### 1. Concurrent Stress Benchmark (50 Workers, 2,000 Requests)

```bash
cd data-plane-proxy && ZS_DEFAULT_RATE_LIMIT=50000 ZS_DEFAULT_BURST=10000 go run ./cmd/loadtest -n 2000 -c 50
```

| Mode | Workers | Requests | 200 OK Rate | Errors / 429 | Throughput (RPS) | P50 | P95 | P99 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Direct to Backend** | 50 | 2,000 | 100.00% | 0 | **7,518.3 RPS** | 3.74ms | 10.05ms | 121.17ms |
| **Through ZetaShield** | 50 | 2,000 | **100.00%** | **0** | **4,625.1 RPS** | 5.65ms | 32.55ms | 133.21ms |

> **Concurrent Result:** **4,625.1 requests/sec** sustained with **0% error rate** and only **~1.915ms** median enforcement overhead under 50 concurrent workers.

### 2. Sequential Baseline Enforcement Overhead (500 Requests)

| Mode | Mean Latency | Median (P50) | Median Enforcement Overhead |
| :--- | :---: | :---: | :--- |
| **Direct to Backend** | 0.58ms | 0.58ms | — |
| **Through ZetaShield (V2.2)** | ~1.06ms | ~1.06ms | **`~0.478ms`** *(20% faster than V1.0 `~0.60ms`)* |

---

## Project Structure

```text
Zero-Trust-Micro-Proxy/
├── .github/workflows/ci.yml       # GitHub Actions CI (vet + build + race-checked unit tests)
├── .env.example                   # Production secret & Cloud SAN configuration template
├── Makefile                       # Developer/operator shortcuts (make race, up, demo, bench)
├── certs/                         # OpenSSL PKI scripts (generate_ca.sh, issue_cert.sh)
├── control-plane/
│   └── zetashield_ctl.py          # Operator CLI (status, revoke, mode, discover, policy-push, approve)
├── data-plane-proxy/
│   ├── main.go                    # mTLS gateway, TLS interceptor, dynamic cert hot-reload
│   ├── policy.go                  # Lock-free atomic snapshot engine & in-place policy persistence
│   ├── control.go                 # Authenticated :8444 REST APIs (/policy, /approve, /revoke, /mode, SSE)
│   ├── audit.go                   # Non-blocking SHA-256 hash-chain audit logger & recovery
│   ├── proxy.go                   # Pre-warmed reverse proxies + Hop-2 HMAC-SHA256 signer
│   ├── ratelimit.go               # Per-identity & TLS handshake token-bucket limiters
│   ├── policy_test.go             # 29+ race-checked unit tests (self-contained ephemeral certs)
│   └── cmd/
│       ├── loadtest/main.go       # V2.2 concurrent mTLS stress harness (-n, -c flags)
│       └── verifyaudit/main.go    # Standalone SHA-256 ledger integrity verifier CLI
├── deploy/
│   ├── vps_setup.sh               # 1-command Linux Cloud VPS bootstrapper (AWS/DO/Azure/Hetzner)
│   ├── CLOUD_DEPLOY.md            # Production Cloud VPS runbook & SSH tunneling guide
│   └── policy.docker.yaml         # Declarative Docker mesh rules (:rw mounted)
├── mock-apps/
│   ├── orders_api.py              # ThreadingHTTPServer Orders backend (:9091, Hop-2 HMAC verified)
│   ├── payments_api.py            # ThreadingHTTPServer Payments backend (:9092, Hop-2 HMAC verified)
│   ├── client.py                  # 7-Test adversarial verification suite
│   └── redteam_sim.py             # Continuous multi-vector red-team traffic simulator
├── telemetry-dashboard/
│   └── index.html                 # V2.2 Cyber-SOC Console & Interactive Policy Studio
└── docker-compose.yml             # 3-bridge network isolation orchestration
```

---

## Quick Start

### 1. Prerequisites
* **Go 1.21+** | **Docker & Docker Compose** | **Python 3.8+** *(standard library only)* | **OpenSSL** & **Bash**

### 2. Issue mTLS Certificates & Start the 3-Bridge Mesh
```bash
# 1. Generate Root CA, service certificates, proxy SAN cert, and untrusted attacker cert
make certs

# 2. Build and start the 3-bridge isolated Docker mesh
docker compose up --build -d
```

### 3. Open the Cyber-SOC Console & Operator CLI
Visit **[http://localhost:8444/](http://localhost:8444/)** in your browser to view the live SVG Cyber-Mesh topology, real-time SHA-256 audit ledger, 1-click Threat Containment kill-switches, and Interactive Policy Studio.

Manage the gateway dynamically from the CLI:
```bash
python control-plane/zetashield_ctl.py status
python control-plane/zetashield_ctl.py mode learning
python control-plane/zetashield_ctl.py approve orders-service /payments/ GET
python control-plane/zetashield_ctl.py revoke frontend-service
python control-plane/zetashield_ctl.py unrevoke frontend-service
python control-plane/zetashield_ctl.py policy-push deploy/policy.docker.yaml
python control-plane/zetashield_ctl.py rotate-cert proxy 90
```

### 4. Run Verification & Red-Team Simulators
```bash
# 7-Test Adversarial Matrix (Expected: 200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503)
cd mock-apps && python client.py

# Continuous Red-Team & Mixed Telemetry Simulator
python mock-apps/redteam_sim.py --count 25

# Verify Tamper-Evident SHA-256 Ledger Integrity inside the Gateway
docker exec zeta-gateway /app/verifyaudit -file /app/logs/audit.log.jsonl
```

### 5. Deploy to a Cloud VPS (AWS EC2 / DigitalOcean / Azure / Hetzner)
See **[deploy/CLOUD_DEPLOY.md](deploy/CLOUD_DEPLOY.md)** for the complete production guide, or run on a fresh Linux server:
```bash
bash deploy/vps_setup.sh --configure-ufw
```

---

## The 7-Test Adversarial Matrix

| Test | Scenario | Expected Result | Security Guarantee Demonstrated |
| :---: | :--- | :---: | :--- |
| **1** | Authorized Access (`frontend` $\to$ `orders`) | **200 OK** | Valid SPIFFE mTLS flow proxied with Hop-2 HMAC signature. |
| **2** | No Certificate (Anonymous) | **495 `TLS_REJECT`** | Identity mandatory at transport layer; handshake drop logged. |
| **3** | Authorized Identity, Unauthorized Path (`/admin/delete`) | **403 Forbidden** | Deny-by-default PBAC enforcement. |
| **4** | Lateral Movement (`orders` $\to$ `payments`) | **403 Forbidden** | East-West micro-segmentation + kernel bridge isolation. |
| **5** | Authorized Access (`payments` $\to$ Own Domain) | **200 OK** | Least-privilege access to owned service domain granted. |
| **6** | Forged Cert (Valid SAN, Untrusted CA) | **495 `TLS_REJECT`** | Trust validated against Root CA issuer, not self-claims. |
| **7** | Valid Request, Dead Backend (`inventory`) | **503 Fail-Closed** | Upstream outage fails closed without bypassing policy. |

---

## Automated Unit & Race Testing

All policy matching, L7 traversal guards, token-bucket rate limiting, SHA-256 tamper detection, admin token auth, live policy push/promotion, and self-contained ephemeral X.509 bundle reloads are tested under Go's Race Detector:

```bash
cd data-plane-proxy
go vet ./...
go test -v -race -count=1 ./...
```

---

## Design Evolution

| Version | Architecture | Milestone |
| :--- | :--- | :--- |
| **V0.1** | 4-Hop Sidecar Mesh | Initial prototype; higher cross-hop latency. |
| **V1.0** | Consolidated 2-Hop Gateway | Cut median overhead to `~0.60ms`, strict mTLS & SPIFFE SANs. |
| **V2.0** | Containerized Mesh | Docker Compose orchestration & policy hot-reload. |
| **V2.1** | Enterprise Hardened Engine | 3-Bridge kernel containment, Hop-2 HMAC, lock-free atomic snapshots, SHA-256 ledger, `:8444` Control Plane & Kill-Switch. |
| **V2.2** | **Cyber-SOC & Cloud VPS Edition** | **Interactive Policy Studio (`POST /policy`, `POST /approve`), 4,625 RPS concurrent harness, Cloud VPS 1-command bootstrapper.** |

---

## Academic Context

* **Course:** B.Tech Capstone Project (Phase I & Phase II) — VIT Bhopal University (SCSE)
* **Group:** 39
* **Supervisor:** Dr. Sajjad Ahmed
* **Team:** Karthik P.H.S.R (Lead), Sahil S. Thakkar, Shaivyaa Sharma, Subeer Srivastava, Sameep Upadhyay
