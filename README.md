# ZetaShield V2.3 Enterprise — Zero-Trust Micro-Segmentation Platform

[![CI](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml)

A pure-Go, zero-dependency **Layer-7 Zero-Trust micro-segmentation platform**. ZetaShield enforces mutual TLS (mTLS) with SPIFFE cryptographic identities, deny-by-default PBAC authorization, 4-bridge Linux kernel network segmentation, Hop-2 HMAC-SHA256 backend authentication, an automated **Micro-CA & Workload Attestation Server (`zeta-ca`)**, tamper-evident SHA-256 audit logging, and real-time Cyber-SOC governance.

---

## Core Enterprise Capabilities

* **Automated Micro-CA & Workload Attestation (`zeta-ca` / Mini-SPIRE):** Pure-Go PKI server (`:8445`) isolates `ca-key.pem` so workload private keys never leave their host. Mints single-use bootstrap Join Tokens (`zs_join_...`) with atomic replay neutralization, enforces CSR Proof-of-Possession + SAN anti-spoofing, signs short-lived **24-hour X.509 SVIDs**, and blocks renewals of revoked identities (`403 Forbidden`).
* **Strict Mutual TLS & SPIFFE SAN Extraction:** Intercepts unauthenticated or untrusted certificates via `GetConfigForClient` (`status 495 TLS_REJECT`) and binds requests to unforgeable X.509 URI SANs (`spiffe://zetashield.local/ns/default/sa/<service>`).
* **Lock-Free Atomic Policy Snapshots:** Reads immutable configuration pointers (`sync/atomic.Pointer[GatewaySnapshot]`) with zero mutex contention across concurrent workers while hot-swapping policy updates atomically in microseconds.
* **Multi-Bridge Kernel Network Isolation + Hop-2 HMAC Proof:** Separates public ingress, PKI attestation, and internal microservice domains across **4 isolated Docker networks** (`zeta-ingress-net`, `zeta-ca-net`, `zeta-orders-net`, `zeta-payments-net`) with **zero exposed backend ports**. Backends verify `X-ZetaShield-Signature` (HMAC-SHA256) and fail closed with `401 Unauthorized` on direct bypass attempts.
* **Layer-7 Hardening & Token-Bucket Rate Limiting:** Rejects path traversal exploits (`..`, `\`, `%2e%2e`, `\x00`) at segment boundaries (`400 Bad Request`) and enforces per-identity thread-safe token buckets (`429 Too Many Requests`).
* **Tamper-Evident SHA-256 Audit Ledger:** Non-blocking logger chains every decision into an unbroken Merkle-style SHA-256 hash chain persisted to `audit.log.jsonl` (resuming seamlessly across restarts), verifiable via `/app/verifyaudit`.
* **Interactive Cyber-SOC Console, Policy Studio & PKI Studio (`:8444`):** Loopback-isolated SOC web console featuring an animated SVG Cyber-Mesh topology, live SSE cryptographic ledger with forensic block modal, 1-Click RAM Kill-Switch, Learning Mode **1-Click Rule Promotion** (`POST /api/v1/policy/approve`), **Live `policy.yaml` Editor** (`POST /api/v1/policy`), and **🔐 PKI & Attestation Studio** (`/api/v1/ca/*`).
* **1-Command 6-Pillar Master Verifier:** `make verify-all` (`scripts/verify_enterprise.py`) mathematically proves mTLS/PBAC, 3-layer isolation + Hop-2 HMAC, Micro-CA anti-replay attestation, Control Plane Auth + Kill-Switch, Learning Mode discovery, and SHA-256 hash-chain integrity in one command.

---

## Architecture (V2.3 4-Container Isolated Mesh)

```text
  WORKLOADS / ADVERSARIES                 ZETASHIELD ENTERPRISE PLATFORM               ISOLATED BACKEND BRIDGES
                                       ┌────────────────────────────────────┐
  frontend-service ──mTLS──┐           │  zeta-gateway (:8443 Data Plane)   │             ┌──▶ orders-api   :9091
  orders-service   ──mTLS──┼──────────▶│  • GetConfigForClient mTLS/SPIFFE  │─[orders-net]┤    (HMAC Verified)
  enrolled SVID    ──mTLS──┘           │  • Lock-Free Atomic Policy + Rate  │             │    (No Host Ports)
  attacker (no/forged cert)──✗ 495 ───▶│  • Hop-2 HMAC-SHA256 Signer       │─[pay-net]───┼──▶ payments-api :9092
                                       ├────────────────────────────────────┤             │    (HMAC Verified)
  SOC Browser / CLI / Tunnel           │  Gateway Control (:8444 Loopback)  │             └──▶ dead-host    :9099
  http://127.0.0.1:8444 ──────────────▶│  • Policy Studio + 1-Click Revoke  │                  (503 Fail-Closed)
                                       │  • /api/v1/ca/* Proxy + SSE Ledger │
                                       └──────────────────┬─────────────────┘
                                                          │ zeta-ca-net
                                                          ▼
  enroll.py (Local Key + CSR + Token)  ┌────────────────────────────────────┐
  http://127.0.0.1:8445 ──────────────▶│  zeta-ca (:8445 Micro-CA Server)   │
                                       │  • Isolated Root CA Key (ca-key)   │
                                       │  • Atomic Burn Join Tokens (24h)   │
                                       └────────────────────────────────────┘
```

---

## Performance Benchmarks

Measured locally using [cmd/loadtest/main.go](data-plane-proxy/cmd/loadtest/main.go) comparing direct HTTP calls against full Zero-Trust mTLS enforcement (mTLS + SPIFFE SAN extraction + atomic PBAC + token-bucket + Hop-2 HMAC signing + SHA-256 audit queuing).

### 1. Concurrent Stress Benchmark (50 Workers, 2,000 Requests)

```bash
cd data-plane-proxy && ZS_DEFAULT_RATE_LIMIT=50000 ZS_DEFAULT_BURST=10000 go run ./cmd/loadtest -n 2000 -c 50
```

| Mode | Workers | Requests | 200 OK Rate | Errors / 429 | Throughput (RPS) | P50 | P95 | P99 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Direct to Backend** | 50 | 2,000 | 100.00% | 0 | **7,518.3 RPS** | 3.74ms | 10.05ms | 121.17ms |
| **Through ZetaShield** | 50 | 2,000 | **100.00%** | **0** | **4,625.1 RPS** | 5.65ms | 32.55ms | 133.21ms |

> **Concurrent Result:** **4,625.1 requests/sec** sustained with **0% error rate**, **0 data races**, and only **~1.915ms** median enforcement overhead under 50 concurrent workers.

### 2. Sequential Baseline Enforcement Overhead (500 Requests)

| Mode | Mean Latency | Median (P50) | Median Enforcement Overhead |
| :--- | :---: | :---: | :--- |
| **Direct to Backend** | 0.58ms | 0.58ms | — |
| **Through ZetaShield (V2.3)** | ~1.06ms | ~1.06ms | **`~0.478ms`** *(20% faster than V1.0 `~0.60ms`)* |

---

## Project Structure

```text
Zero-Trust-Micro-Proxy/
├── .github/workflows/ci.yml       # Race-checked CI across data-plane-proxy & control-plane/ca-server
├── .env.example                   # Production secret & Cloud SAN configuration template
├── Makefile                       # Operator shortcuts (make certs, race, up, verify-all, bench)
├── certs/                         # OpenSSL Root CA & baseline PKI scripts
├── control-plane/
│   ├── ca-server/                 # Pure-Go Micro-CA & Workload Attestation Server (:8445)
│   │   ├── ca.go, main.go         # Single-use Join Tokens, CSR anti-spoofing, 24h SVID signing
│   │   ├── ca_test.go             # Adversarial PKI & 10-goroutine replay race tests
│   │   └── go.mod                 # Zero external dependencies
│   ├── enroll.py                  # Zero-key-transfer local CSR enrollment client
│   ├── zetashield_ctl.py          # Control Plane & PKI CLI (mint-token, policy-push, revoke, mode)
│   └── README.md                  # Control Plane & Micro-CA API documentation
├── data-plane-proxy/
│   ├── main.go                    # mTLS gateway, TLS interceptor, dynamic cert hot-reload
│   ├── policy.go                  # Lock-free atomic snapshot engine & in-place policy persistence
│   ├── control.go                 # Authenticated :8444 APIs (/policy, /approve, /ca/*, /revoke, SSE)
│   ├── audit.go                   # Non-blocking SHA-256 hash-chain audit logger & recovery
│   ├── proxy.go                   # Pre-warmed reverse proxies + Hop-2 HMAC-SHA256 signer
│   ├── ratelimit.go               # Per-identity & TLS handshake token-bucket limiters
│   ├── policy_test.go             # Self-contained race-checked Data & Control Plane unit tests
│   └── cmd/
│       ├── loadtest/main.go       # Concurrent mTLS stress harness (-n, -c flags)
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
├── scripts/
│   └── verify_enterprise.py       # 1-Command 6-Pillar Enterprise Security Verifier
├── telemetry-dashboard/
│   └── index.html                 # Cyber-SOC Console, Policy Studio & PKI Attestation Studio
├── Dockerfile.ca                  # Multi-stage alpine build for zeta-ca
├── Dockerfile.gateway             # Multi-stage alpine build for zeta-gateway
├── Dockerfile.backend             # Python microservice image
└── docker-compose.yml             # 4-container / 4-bridge Zero-Trust orchestration
```

---

## Quick Start

### 1. Issue Baseline PKI & Launch the 4-Container Mesh
```bash
# Generate Root CA + baseline certs (one-time bootstrap)
make certs

# Build and start zeta-gateway, zeta-ca, zeta-orders, and zeta-payments
make up
```

### 2. Run the 1-Command 6-Pillar Enterprise Audit
Verify mTLS/PBAC, 3-layer isolation + Hop-2 HMAC, Micro-CA token enrollment & replay rejection, Control Plane Auth + Kill-Switch, Learning Mode auto-discovery, and SHA-256 ledger integrity in a single pass:
```bash
make verify-all
# or directly: python scripts/verify_enterprise.py
```

### 3. Open Cyber-SOC Console, Policy Studio & PKI Attestation Studio
Visit **[http://localhost:8444/](http://localhost:8444/)** in your browser:
* **Policy Studio (`🔍 Policies & Discovery`):** Promote Learning Mode flows in 1 click or edit/hot-deploy `policy.yaml` directly.
* **PKI & Attestation (`🔐 PKI & Attestation`):** Mint single-use Join Tokens and monitor live issued 24h SPIFFE SVIDs.
* **CLI Fleet Governance & Zero-Key-Transfer Enrollment:**
  ```bash
  python control-plane/zetashield_ctl.py mint-token billing-service --ttl-hours 24
  python control-plane/enroll.py --token zs_join_<token> --out ./certs --name billing-service
  python control-plane/zetashield_ctl.py issued-certs
  python control-plane/zetashield_ctl.py revoke frontend-service
  ```

### 4. Deploy to a Cloud VPS (AWS EC2 / DigitalOcean / Azure / Hetzner)
See **[deploy/CLOUD_DEPLOY.md](deploy/CLOUD_DEPLOY.md)** for the full production runbook, or run on a fresh Linux server:
```bash
bash deploy/vps_setup.sh --configure-ufw
```

---

## Automated Testing & CI (Race-Detector Verified)

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs `go vet ./...`, `go build ./...`, and `go test -v -race -count=1 ./...` on **both** pure-Go modules on every push and PR:

* **`data-plane-proxy/`:** Policy/routing matching, L7 traversal guards, token-bucket rate limiting, SHA-256 tamper detection, Admin-Token auth, live policy push & 1-click promotion, CA passthrough, and self-contained ephemeral X.509 bundle reloads.
* **`control-plane/ca-server/`:** Valid 24h SVID issuance + Root CA chaining, **10-goroutine concurrent token replay protection** (`1 OK`, `9 x 401`), **CSR SAN spoofing neutralization**, expired/unauthenticated token rejection, and **revocation-blocked renewal** (`403 Forbidden`).

Run all checks locally via:
```bash
make vet && make build && make race
```

---

## Design Evolution

| Version | Architecture | Milestone |
| :--- | :--- | :--- |
| **V0.1** | 4-Hop Sidecar Mesh | Initial prototype; higher cross-hop latency. |
| **V1.0** | Consolidated 2-Hop Gateway | Cut median overhead to `~0.60ms`, strict mTLS & SPIFFE SANs. |
| **V2.0** | Containerized Mesh | Docker Compose orchestration & policy hot-reload. |
| **V2.1** | Enterprise Hardened Engine | 3-Bridge kernel containment, Hop-2 HMAC, lock-free atomic snapshots, SHA-256 ledger, `:8444` Control Plane & Kill-Switch. |
| **V2.2** | Cyber-SOC & Cloud VPS Kit | Interactive Policy Studio (`POST /policy`, `/approve`), `4,625 RPS` concurrent stress harness, `vps_setup.sh`. |
| **V2.3** | **Automated Micro-CA & Enterprise Verifier** | **Pure-Go `zeta-ca` (Mini-SPIRE), single-use Join Tokens, `enroll.py` local keygen, Cyber-SOC PKI Studio, 6-pillar `verify_enterprise.py`.** |

---

## Academic Context

* **Course:** B.Tech Capstone Project (Phase I & Phase II) — VIT Bhopal University (SCSE)
* **Group:** 39
* **Supervisor:** Dr. Sajjad Ahmed
* **Team:** Karthik P.H.S.R (Lead), Sahil S. Thakkar, Shaivyaa Sharma, Subeer Srivastava, Sameep Upadhyay
