# ZetaShield V2.3 PKI & Certificate Infrastructure (`certs/`)

This directory holds generated Root CA (`ca.pem`, `ca-key.pem`) and X.509 SPIFFE SVID leaf certificates at runtime. Generated `*.pem`, `*.csr`, `*.srl`, and `san.cnf` files are intentionally gitignored so private keys are never committed.

## Two Supported Certificate Workflows

1. **Automated Pure-Go Micro-CA (`zeta-ca` on `:8445` — V2.3 Recommended):**
   - Keeps `ca-key.pem` isolated inside the `zeta-ca` container.
   - Operators mint single-use 5-minute bootstrap Join Tokens (`zs_join_...`) via CLI (`python control-plane/zetashield_ctl.py mint-token <service>`) or the Cyber-SOC **PKI & Attestation** modal.
   - Workloads generate private keys locally (`python control-plane/enroll.py --token zs_join_... --out ./certs --name <service>`) and transmit only the PKCS#10 CSR—private keys never traverse the network.
2. **Offline OpenSSL Bootstrap (`make certs`):**
   - `generate_ca.sh`: Generates the 4096-bit RSA `ZetaShield Root CA` (`ca.pem`).
   - `issue_cert.sh <service> [days]`: Issues SPIFFE URI SAN certificates (`spiffe://zetashield.local/ns/default/sa/<service>`) plus `ZS_EXTRA_SANS` (`IP:`/`DNS:`) for `proxy.pem`.
