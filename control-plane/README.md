# ZetaShield Control Plane, Fleet Governance & Micro-CA (`control-plane/`)

The **ZetaShield Control Plane** unifies runtime Zero-Trust policy enforcement, 1-click threat containment, interactive Cyber-SOC governance, and an **Automated Micro-CA & Workload Attestation Server (`ca-server/`)**.

---

## 1. Architecture & Decoupled Control/PKI Listeners

```text
  Operator / Remote Workload
   ├── Cyber-SOC UI & REST   ──▶  Gateway Control Plane (127.0.0.1:8444)
   │                                 ├── /api/v1/{status,audit,events,mode,revoke}
   │                                 ├── /api/v1/policy & /api/v1/policy/approve
   │                                 └── /api/v1/ca/* ──passthrough──▶ zeta-ca (:8445)
   │
   └── enroll.py (Local Keygen + CSR + Join Token) ────▶ Micro-CA Server (127.0.0.1:8445)
                                                           ├── POST /ca/v1/tokens (Admin Auth)
                                                           ├── POST /ca/v1/sign   (Atomic Burn + Anti-Spoof)
                                                           ├── POST /ca/v1/renew  (Gateway Revocation Check)
                                                           └── GET  /ca/v1/issued (SVID Registry)
```

---

## 2. Automated Micro-CA Server (`control-plane/ca-server/`)

Built in **pure Go standard library** (zero third-party dependencies), `zeta-ca` eliminates manual OpenSSL script workflows and prevents CA private key exposure:

* **Root CA Isolation:** Only `zeta-ca` mounts `ca-key.pem`. Data plane workloads generate their private keys locally and only transmit PKCS#10 Certificate Signing Requests (CSRs).
* **Atomic Single-Use Bootstrap Join Tokens (`POST /ca/v1/tokens`):** Protected by `X-ZetaShield-Admin-Token` (`crypto/subtle.ConstantTimeCompare`). Mints a 256-bit cryptographically random token (`zs_join_...`) bound to an attested SPIFFE identity with a 5-minute enrollment window.
* **CSR Proof-of-Possession & SAN Anti-Spoofing (`POST /ca/v1/sign`):**
  1. Atomically burns the single-use token inside a mutex **before** parsing or signing (preventing concurrent replay races).
  2. Verifies `csr.CheckSignature()` to confirm private-key possession.
  3. **Ignores all CSR-supplied `Subject`, `URI SAN`, and `DNS` claims**, stamping exclusively the server-attested SPIFFE identity (`spiffe://zetashield.local/ns/default/sa/<service>`) into a short-lived **24-hour X.509 SVID**.
* **Revocation-Aware Renewal (`POST /ca/v1/renew`):** Verifies the caller's active SVID chains to the Root CA and queries the Gateway (`ZS_GATEWAY_CONTROL_URL/api/v1/status`)—failing closed with `403 Forbidden` if the identity has been revoked via the Kill-Switch.

---

## 3. Zero-Touch Enrollment Workflow (`enroll.py` & `zetashield_ctl.py`)

### A. Mint a Single-Use Join Token
```bash
python control-plane/zetashield_ctl.py mint-token billing-service --ttl-hours 24
```

### B. Enroll Workload Locally (Private Key Never Leaves Host)
```bash
python control-plane/enroll.py \
  --token zs_join_<64-hex> \
  --ca-url http://127.0.0.1:8445 \
  --out ./certs \
  --name billing-service
```

### C. Inspect Issued SVIDs Registry
```bash
python control-plane/zetashield_ctl.py issued-certs
```

---

## 4. Control Plane CLI Reference (`zetashield_ctl.py`)

| Command | Usage | Description |
| :--- | :--- | :--- |
| `status` | `python zetashield_ctl.py status` | Cluster mode, metrics, routes, and SHA-256 ledger attestation. |
| `revoke` / `unrevoke` | `python zetashield_ctl.py revoke <id>` | 1-Click RAM Kill-Switch blocking/restoring an identity in <1ms. |
| `mode` | `python zetashield_ctl.py mode <enforce\|learning>` | Toggle strict deny enforcement vs non-blocking discovery mode. |
| `discover` | `python zetashield_ctl.py discover` | Output candidate YAML rules from observed Learning Mode flows. |
| `policy-get` | `python zetashield_ctl.py policy-get` | Print active serialized `policy.yaml` from Gateway memory. |
| `policy-push` | `python zetashield_ctl.py policy-push <file>` | Validate, hot-swap atomically, and persist a local policy YAML file. |
| `approve` | `python zetashield_ctl.py approve <id> <prefix> <methods>` | Promote a Learning Mode flow into persisted `policy.yaml`. |
| `mint-token` | `python zetashield_ctl.py mint-token <service>` | Mint a single-use bootstrap Join Token on `zeta-ca`. |
| `issued-certs` | `python zetashield_ctl.py issued-certs` | List all short-lived SVIDs signed by `zeta-ca`. |
| `rotate-cert` | `python zetashield_ctl.py rotate-cert <service>` | Rotate X.509 cert on disk triggering atomic Gateway TLS reload. |
| `verify` | `python zetashield_ctl.py verify` | Verify the unbroken SHA-256 cryptographic audit ledger. |

---

## 5. Adversarial PKI Test Suite (`control-plane/ca-server/ca_test.go`)

Run under Go's Race Detector:
```bash
cd control-plane/ca-server
go vet ./...
go test -v -race -count=1 ./...
```
Covers: valid 24h SVID issuance + Root CA chaining, **10-goroutine concurrent join-token replay protection** (`1 OK`, `9 x 401`), **CSR SAN spoofing neutralization**, expired/unauthenticated token rejection, and **revocation-blocked SVID renewal** (`403 Forbidden`).
