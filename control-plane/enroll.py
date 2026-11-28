#!/usr/bin/env python3
"""enroll.py — ZetaShield Zero-Touch Workload PKI Enroller
Generates a 2048-bit RSA private key LOCALLY (never transmitted over the network),
creates a PKCS#10 CSR, exchanges a single-use Join Token with zeta-ca (/ca/v1/sign),
and stores the short-lived signed X.509 SPIFFE SVID + Root CA bundle.

Zero external dependencies (Python 3.8+ standard library + system OpenSSL)."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def find_openssl():
    candidates = []
    which_path = shutil.which("openssl")
    if which_path and "WindowsApps" not in which_path:
        candidates.append(which_path)
    if sys.platform == "win32":
        candidates.extend([
            r"C:\Program Files\Git\usr\bin\openssl.exe",
            r"C:\Program Files\Git\mingw64\bin\openssl.exe",
        ])
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    print("[ERROR] Could not locate an OpenSSL executable on PATH or Git for Windows.", file=sys.stderr)
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="ZetaShield Workload SVID Enroller")
    parser.add_argument("--token", required=True, help="Single-use Bootstrap Join Token (zs_join_...)")
    parser.add_argument("--ca-url", default=os.environ.get("ZS_CA_URL", "http://127.0.0.1:8445"),
                        help="Micro-CA Server base URL (default: http://127.0.0.1:8445)")
    parser.add_argument("--out", default=".", help="Output directory for private key, signed cert, and ca.pem")
    parser.add_argument("--name", default="", help="Optional workload file prefix (defaults to attested service name)")
    args = parser.parse_args()

    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    openssl_bin = find_openssl()
    env = os.environ.copy()
    env["MSYS_NO_PATHCONV"] = "1"

    base_name = args.name.strip() if args.name.strip() else f".tmp_enroll_{os.getpid()}"
    key_path = os.path.join(out_dir, f"{base_name}-key.pem")
    cn_name = args.name.strip() if args.name.strip() else "zetashield-workload"

    # 1. Generate 2048-bit RSA private key locally (never leaves workload host)
    gen_res = subprocess.run(
        [openssl_bin, "genrsa", "-out", key_path, "2048"],
        env=env, capture_output=True, text=True
    )
    if gen_res.returncode != 0:
        print(f"[ERROR] OpenSSL private key generation failed:\n{gen_res.stderr}", file=sys.stderr)
        sys.exit(1)
    try:
        os.chmod(key_path, 0o600)
    except Exception:
        pass

    # 2. Generate CSR in memory (stdout)
    csr_res = subprocess.run(
        [openssl_bin, "req", "-new", "-batch", "-key", key_path, "-subj", f"/CN={cn_name}"],
        env=env, capture_output=True, text=True
    )
    if csr_res.returncode != 0 or "BEGIN CERTIFICATE REQUEST" not in csr_res.stdout:
        print(f"[ERROR] OpenSSL CSR generation failed:\n{csr_res.stderr}", file=sys.stderr)
        sys.exit(1)
    csr_pem = csr_res.stdout

    # 3. Exchange Join Token + CSR with Micro-CA (/ca/v1/sign)
    ca_url = args.ca_url.rstrip("/")
    sign_url = f"{ca_url}/ca/v1/sign"
    payload = json.dumps({"token": args.token.strip(), "csr_pem": csr_pem}).encode("utf-8")
    req = urllib.request.Request(
        sign_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        # Clean up unused temporary key if bootstrap token failed
        if not args.name.strip() and os.path.exists(key_path):
            os.remove(key_path)
        print(f"[ERROR] Enrollment rejected (HTTP {e.code}): {err_body}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        if not args.name.strip() and os.path.exists(key_path):
            os.remove(key_path)
        print(f"[ERROR] Failed to contact Micro-CA at {sign_url}: {e}", file=sys.stderr)
        sys.exit(1)

    resolved_name = args.name.strip() or data.get("service") or "workload"
    final_key_path = os.path.join(out_dir, f"{resolved_name}-key.pem")
    if final_key_path != key_path:
        os.replace(key_path, final_key_path)

    cert_path = os.path.join(out_dir, f"{resolved_name}.pem")
    ca_path = os.path.join(out_dir, "ca.pem")

    with open(cert_path, "w", encoding="utf-8") as f:
        f.write(data["cert_pem"])
    with open(ca_path, "w", encoding="utf-8") as f:
        f.write(data["ca_pem"])

    print("╔════════════════════════════════════════════════════════════════╗")
    print("║  ✅ ZetaShield Workload SVID Enrolled Successfully             ║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print(f"  SPIFFE ID  : {data.get('spiffe_id')}")
    print(f"  Serial     : {data.get('serial')}")
    print(f"  Expires At : {data.get('expires_at')}")
    print(f"  Private Key: {final_key_path} (generated locally, never sent over wire)")
    print(f"  Signed Cert: {cert_path}")
    print(f"  Root CA    : {ca_path}")


if __name__ == "__main__":
    main()
