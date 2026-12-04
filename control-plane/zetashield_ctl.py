#!/usr/bin/env python3
"""zetashield_ctl.py — ZetaShield Enterprise Control Plane CLI
Operator tool for dynamic fleet management, 1-click revocation kill-switches,
live learning mode toggles, and cryptographic ledger attestation.

Zero external dependencies (Python standard library only)."""

import json
import os
import sys
import urllib.error
import urllib.request

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

CONTROL_URL = os.environ.get("ZS_CONTROL_URL", "http://127.0.0.1:8444")
CA_URL = os.environ.get("ZS_CA_URL", "http://127.0.0.1:8445")
ADMIN_TOKEN = os.environ.get("ZS_ADMIN_TOKEN", "zetashield-admin-secret-2026")


def _req(path, method="GET", data=None, base_url=None):
    target_base = (base_url or CONTROL_URL).rstrip("/")
    url = f"{target_base}{path}"
    headers = {
        "Content-Type": "application/json",
        "X-ZetaShield-Admin-Token": ADMIN_TOKEN,
    }
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        print(f"[ERROR] HTTP {e.code}: {e.read().decode()}")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Failed to connect to endpoint at {url}: {e}")
        print("Ensure the ZetaShield Gateway (:8444) / Micro-CA (:8445) services are running.")
        sys.exit(1)


def cmd_status():
    data = _req("/api/v1/status")
    ledger = data.get("ledger", {})
    metrics = data.get("metrics", {})
    mode = data.get("mode", "enforce").upper()

    print("╔════════════════════════════════════════════════════════════════╗")
    print(f"║  ZetaShield {data.get('version', 'V2.3')} Control Plane — Cluster Status          ║")
    print("╠════════════════════════════════════════════════════════════════╣")
    print(f"║  Active Mode : {mode:<47}║")
    print(f"║  Uptime      : {data.get('uptime_sec', 0):<5} seconds{' ' * 40}║")
    
    intact = ledger.get("intact", False)
    badge = "✅ CRYPTOGRAPHICALLY INTACT" if intact else "❌ TAMPER DETECTED"
    print(f"║  Audit Ledger: {badge:<47}║")
    print(f"║  Blocks Count: {ledger.get('verified_records', 0):<47}║")
    latest_hash = ledger.get("latest_hash", "0000...")
    print(f"║  Latest Hash : {latest_hash[:45]}... ║")
    print("╠════════════════════════════════════════════════════════════════╣")
    print(f"║  METRICS     : Total: {metrics.get('total', 0)} | Allow: {metrics.get('allow', 0)} | Blocked: {metrics.get('deny', 0) + metrics.get('tls_reject', 0)} | Error: {metrics.get('error', 0)} ║")
    print(f"║                Shadow: {metrics.get('shadow_deny', 0)} | Handshake Drops: {metrics.get('tls_reject', 0)}                   ║")
    print("╚════════════════════════════════════════════════════════════════╝")

    revoked = data.get("revoked_identities", [])
    print(f"\n[Active Revocations (Kill-Switch)]: {len(revoked)} identities revoked")
    for r in revoked:
        print(f"  ❌ {r}")

    routes = data.get("routes", {})
    print(f"\n[Active Routes]: {len(routes)} upstream targets")
    for prefix, target in routes.items():
        print(f"  • {prefix:<15} -> {target}")

    discovered = data.get("discovered_rules", [])
    if discovered:
        print(f"\n[Policy Discovery]: {len(discovered)} unmapped flows observed in Learning Mode")
        print("Run 'python control-plane/zetashield_ctl.py discover' to see candidate YAML rules.")


def cmd_revoke(identity):
    data = _req("/api/v1/revoke", method="POST", data={"identity": identity, "action": "revoke"})
    print(f"🚨 [KILL-SWITCH ACTIVE] Identity revoked immediately: {data.get('identity')}")
    print("All requests presenting this SPIFFE certificate will be dropped with 403 Forbidden.")


def cmd_unrevoke(identity):
    data = _req("/api/v1/revoke", method="POST", data={"identity": identity, "action": "unrevoke"})
    print(f"✅ [ACCESS RESTORED] Revocation cleared for: {data.get('identity')}")


def cmd_mode(mode_val):
    mode_val = mode_val.lower().strip()
    if mode_val not in ("enforce", "learning"):
        print("Usage: python zetashield_ctl.py mode <enforce|learning>")
        sys.exit(1)
    data = _req("/api/v1/mode", method="POST", data={"mode": mode_val})
    print(f"⚙️ [MODE SWITCHED] Gateway enforcement mode is now: {data.get('mode').upper()}")


def cmd_discover():
    data = _req("/api/v1/status")
    yaml_snippet = data.get("discovered_yaml", "").strip()
    discovered = data.get("discovered_rules", [])
    if not discovered:
        print("No new unmapped flows observed. (Switch to 'learning' mode and run traffic to observe flows).")
        return
    print("=" * 60)
    print(f"ZetaShield Auto-Discovered Policy Rules ({len(discovered)} flows observed):")
    print("=" * 60)
    print(yaml_snippet)
    print("=" * 60)
    print("Append these rules to policy.yaml and switch back to 'enforce' mode.")


def cmd_verify():
    data = _req("/api/v1/status")
    ledger = data.get("ledger", {})
    intact = ledger.get("intact", False)
    if intact:
        print(f"✅ [OK] Verified {ledger.get('verified_records', 0)} tamper-evident audit records.")
        print(f"   Latest block hash: {ledger.get('latest_hash')}")
        print("   Cryptographic SHA-256 chain is 100% intact.")
    else:
        print(f"❌ [TAMPER DETECTED] Ledger verification failed: {ledger.get('error_msg')}")
        sys.exit(1)


def cmd_rotate_cert(service, days=30):
    print(f"🔄 [CERT ROTATION] Initiating zero-downtime rotation for service: '{service}' (validity: {days} days)...")
    
    candidates = [
        os.path.join(os.getcwd(), "certs"),
        os.path.join(os.getcwd(), "../certs"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "../certs"),
    ]
    certs_dir = None
    for c in candidates:
        if os.path.isfile(os.path.join(c, "issue_cert.sh")):
            certs_dir = os.path.abspath(c)
            break

    if not certs_dir:
        print("[ERROR] Could not find certs/ directory containing issue_cert.sh")
        sys.exit(1)

    import subprocess
    cmd = ["bash", "./issue_cert.sh", service, str(days)]
    
    res = subprocess.run(cmd, cwd=certs_dir, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"[ERROR] Certificate rotation failed:\n{res.stderr}")
        sys.exit(1)

    for line in res.stdout.strip().splitlines():
        print(f"  {line}")

    print(f"✅ [SUCCESS] New X.509 certificate and private key written to disk for '{service}'.")
    print("   The ZetaShield Gateway cert-watcher detects modified timestamps and hot-swaps atomically.")


def cmd_policy_get():
    data = _req("/api/v1/policy")
    print(data.get("yaml", "").rstrip())


def cmd_policy_push(yaml_file):
    if not os.path.isfile(yaml_file):
        print(f"[ERROR] Policy YAML file not found: {yaml_file}")
        sys.exit(1)
    with open(yaml_file, "r", encoding="utf-8") as f:
        yaml_content = f.read()
    data = _req("/api/v1/policy", method="POST", data={"yaml": yaml_content})
    print(f"✅ [POLICY DEPLOYED] Hot-swapped in RAM and persisted to disk "
          f"(routes: {data.get('routes_count', 0)}, rules: {data.get('rules_count', 0)})")


def cmd_approve(identity, path_prefix, methods_csv):
    methods = [m.strip().upper() for m in methods_csv.split(",") if m.strip()]
    if not methods:
        print("[ERROR] At least one HTTP method must be specified (e.g. GET or GET,POST)")
        sys.exit(1)
    data = _req("/api/v1/policy/approve", method="POST", data={
        "identity": identity,
        "path_prefix": path_prefix,
        "methods": methods,
    })
    rule = data.get("rule", {})
    print(f"✅ [RULE PROMOTED] Enforced & persisted: {rule.get('Identity') or rule.get('identity')} "
          f"-> {rule.get('PathPrefix') or rule.get('path_prefix')} {rule.get('Methods') or rule.get('methods')}")


def cmd_mint_token(service, ttl_hours=24):
    data = _req("/ca/v1/tokens", method="POST", data={
        "service": service,
        "ttl_hours": ttl_hours,
    }, base_url=CA_URL)
    tok = data.get("token")
    svc = data.get("service", service)
    print("╔════════════════════════════════════════════════════════════════╗")
    print("║  🎟️ Single-Use Workload Join Token Minted                      ║")
    print("╚════════════════════════════════════════════════════════════════╝")
    print(f"  Service   : {svc}")
    print(f"  SPIFFE ID : {data.get('spiffe_id')}")
    print(f"  SVID TTL  : {data.get('ttl_hours')}h")
    print(f"  Token Exp : {data.get('expires_at')}")
    print(f"  Join Token: {tok}")
    print("\nRun on the target workload host:")
    print(f"  python control-plane/enroll.py --token {tok} --ca-url {CA_URL} --out ./certs --name {svc}")


def cmd_issued_certs():
    data = _req("/ca/v1/issued", base_url=CA_URL)
    records = data.get("issued", [])
    print(f"ZetaShield Micro-CA Issued SVID Registry ({len(records)} records)")
    print("-" * 96)
    print(f"{'SERVICE':<20} | {'TYPE':<9} | {'SERIAL':<18} | {'TTL LEFT':<10} | {'SPIFFE ID'}")
    print("-" * 96)
    if not records:
        print("  (No short-lived SVIDs signed by zeta-ca yet)")
        return
    for r in records:
        rem = int(r.get("ttl_remaining_sec", 0))
        hrs, rem_s = divmod(rem, 3600)
        mins = rem_s // 60
        ttl_str = f"{hrs}h {mins:02d}m" if rem > 0 else "EXPIRED"
        serial = (r.get("serial", "")[:16] + "..") if len(r.get("serial", "")) > 16 else r.get("serial", "")
        print(f"{r.get('service', ''):<20} | {r.get('type', ''):<9} | {serial:<18} | {ttl_str:<10} | {r.get('spiffe_id', '')}")


def main():
    if len(sys.argv) < 2:
        print("ZetaShield Enterprise Control Plane CLI")
        print("\nCommands:")
        print("  status                              Show cluster health, mode, metrics, and ledger state")
        print("  revoke <identity>                   Instantly revoke access for a service identity")
        print("  unrevoke <identity>                 Restore access for a revoked service identity")
        print("  mode <enforce|learning>             Toggle dynamic enforcement vs shadow learning mode")
        print("  discover                            Show candidate YAML rules from learning mode")
        print("  policy-get                          Print the live active policy.yaml from the Gateway")
        print("  policy-push <yaml_file>             Validate, hot-deploy, and persist a local policy YAML file")
        print("  approve <id> <prefix> <methods>     Promote a discovered flow directly into active policy")
        print("  mint-token <service> [--ttl-hours]  Mint a single-use bootstrap Join Token for zeta-ca")
        print("  issued-certs                        List short-lived SVIDs issued by the Micro-CA Server")
        print("  verify                              Cryptographically verify SHA-256 ledger integrity")
        print("  rotate-cert <service>               Rotate X.509 certificate on disk for zero-downtime reload")
        sys.exit(0)

    cmd = sys.argv[1].lower()
    if cmd == "status":
        cmd_status()
    elif cmd == "revoke":
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py revoke <service-name|spiffe-uri>")
            sys.exit(1)
        cmd_revoke(sys.argv[2])
    elif cmd == "unrevoke":
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py unrevoke <service-name|spiffe-uri>")
            sys.exit(1)
        cmd_unrevoke(sys.argv[2])
    elif cmd == "mode":
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py mode <enforce|learning>")
            sys.exit(1)
        cmd_mode(sys.argv[2])
    elif cmd == "discover":
        cmd_discover()
    elif cmd == "policy-get":
        cmd_policy_get()
    elif cmd == "policy-push":
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py policy-push <yaml_file>")
            sys.exit(1)
        cmd_policy_push(sys.argv[2])
    elif cmd == "approve":
        if len(sys.argv) < 5:
            print("Usage: python zetashield_ctl.py approve <identity> <path_prefix> <methods_csv>")
            sys.exit(1)
        cmd_approve(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd in ("mint-token", "mint_token"):
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py mint-token <service> [--ttl-hours 24]")
            sys.exit(1)
        svc = sys.argv[2]
        ttl = 24
        if len(sys.argv) >= 5 and sys.argv[3] in ("--ttl-hours", "--ttl"):
            ttl = int(sys.argv[4])
        elif len(sys.argv) == 4 and sys.argv[3].isdigit():
            ttl = int(sys.argv[3])
        cmd_mint_token(svc, ttl)
    elif cmd in ("issued-certs", "issued_certs"):
        cmd_issued_certs()
    elif cmd == "verify":
        cmd_verify()
    elif cmd in ("rotate-cert", "rotate_cert"):
        if len(sys.argv) < 3:
            print("Usage: python zetashield_ctl.py rotate-cert <service-name> [validity-days]")
            sys.exit(1)
        service = sys.argv[2]
        days = int(sys.argv[3]) if len(sys.argv) > 3 else 30
        cmd_rotate_cert(service, days)
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
