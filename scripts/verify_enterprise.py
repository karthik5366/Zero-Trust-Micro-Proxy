#!/usr/bin/env python3
"""scripts/verify_enterprise.py — ZetaShield V2.4 1-Command Master Enterprise Verifier

Proves all 6 Enterprise Security Pillars in a single automated run:
  1. 7-Test mTLS & PBAC Adversarial Matrix (200, TLS_REJECT, 403, 403, 200, TLS_REJECT, 503)
  2. 3-Layer Network Isolation & Hop-2 HMAC Guard (skip with --skip-docker)
  3. Micro-CA Workload Attestation & Anti-Replay (mint -> enroll -> replay 401 -> mTLS 403)
  4. Control Plane Auth (401 without token) & 1-Click Kill-Switch (403 -> 200)
  5. Learning Mode (SHADOW_DENY discovery) & Enforce Rollback (403)
  6. Cryptographic SHA-256 Audit Ledger Integrity (status API + /app/verifyaudit)

Zero external dependencies (Python 3.8+ standard library only)."""

import argparse
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def resolve_repo_root():
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def resolve_certs_dir(repo_root):
    env_dir = os.environ.get("ZS_CERTS_DIR", "").strip()
    if env_dir:
        return os.path.abspath(env_dir)
    return os.path.join(repo_root, "certs")


def mTLS_request(gateway_url, certs_dir, method, path, cert_name=None, cert_dir_override=None, timeout=6):
    ca_file = os.path.join(cert_dir_override or certs_dir, "ca.pem")
    ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=ca_file)
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED

    if cert_name:
        base = cert_dir_override or certs_dir
        cert_file = os.path.join(base, f"{cert_name}.pem")
        key_file = os.path.join(base, f"{cert_name}-key.pem")
        ctx.load_cert_chain(certfile=cert_file, keyfile=key_file)

    url = f"{gateway_url.rstrip('/')}{path}"
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except (ssl.SSLError, ConnectionResetError) as e:
        return "TLS_REJECT", str(e)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError):
            return "TLS_REJECT", str(e.reason)
        if "Connection refused" in str(e):
            return 503, str(e)
        return "ERROR", str(e)


def http_json(url, method="GET", body=None, admin_token=None, timeout=6):
    headers = {"Content-Type": "application/json"}
    if admin_token is not None:
        headers["X-ZetaShield-Admin-Token"] = admin_token
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw}
        return e.code, parsed


def run_cmd(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def verify_pillar_1(gw, certs_dir):
    tests = [
        ("Test 1 (frontend -> /orders/list)", "GET", "/orders/list", "frontend-service", 200),
        ("Test 2 (anonymous / no cert)", "GET", "/orders/list", None, "TLS_REJECT"),
        ("Test 3 (frontend -> /admin/delete)", "GET", "/admin/delete", "frontend-service", 403),
        ("Test 4 (orders -> /payments/balance)", "GET", "/payments/balance", "orders-service", 403),
        ("Test 5 (payments -> /payments/balance)", "GET", "/payments/balance", "payments-service", 200),
        ("Test 6 (forged attacker.pem)", "GET", "/orders/list", "attacker", "TLS_REJECT"),
        ("Test 7 (dead inventory fail-closed)", "GET", "/inventory/status", "frontend-service", 503),
    ]
    details = []
    for label, method, path, cert, expected in tests:
        actual, info = mTLS_request(gw, certs_dir, method, path, cert_name=cert)
        if actual != expected:
            return False, f"{label}: expected {expected}, got {actual} ({info})"
        details.append(f"{expected}")
    return True, f"7/7 assertions passed [{', '.join(details)}]"


def verify_pillar_2_isolation(skip_docker):
    if skip_docker:
        return None, "Skipped container isolation checks (--skip-docker enabled)"

    # 2a. North-South Host -> Backend Port Isolation (9091 & 9092 must refuse connection)
    for port in (9091, 9092):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1.5)
            rc = sock.connect_ex(("127.0.0.1", port))
            if rc == 0:
                return False, f"North-South breach: host port 127.0.0.1:{port} is reachable directly!"

    # 2b. East-West Bridge Isolation (zeta-orders MUST NOT resolve or reach payments:9092)
    ew_cmd = [
        "docker", "exec", os.getenv("ZS_PREFIX", "zeta")+"-orders", "python", "-c",
        """import socket
with socket.create_connection(('127.0.0.1',9091),timeout=2): pass
try:
    with socket.create_connection(('payments',9092),timeout=2): pass
except (socket.gaierror, TimeoutError):
    print('ISOLATED')
"""
    ]
    ew_res = run_cmd(ew_cmd)
    if ew_res.returncode != 0 or ew_res.stdout.strip() != "ISOLATED":
        return False, "East-West isolation not established. Check networks and the positive control."

    # 2c. Hop-2 Cryptographic HMAC Guard (unsigned direct loopback call inside zeta-orders -> 401)
    hmac_cmd = [
        "docker", "exec", os.getenv("ZS_PREFIX", "zeta")+"-orders", "python", "-c",
        (
            "import urllib.request, urllib.error, sys\n"
            "try:\n"
            "  urllib.request.urlopen('http://127.0.0.1:9091/orders/list', timeout=2)\n"
            "  sys.exit(2)\n"
            "except urllib.error.HTTPError as e:\n"
            "  print(e.code)\n"
            "  sys.exit(0 if e.code == 401 else 3)\n"
        )
    ]
    hmac_res = run_cmd(hmac_cmd)
    if hmac_res.returncode != 0:
        return False, f"Hop-2 HMAC guard failed inside zeta-orders: {hmac_res.stdout} {hmac_res.stderr}"

    return True, "North-South refused (9091/9092), East-West blocked (orders !=> payments), Hop-2 unsigned -> 401"


def verify_pillar_3_micro_ca(repo_root, gw, ca_url, admin_token):
    enroll_script = os.path.join(repo_root, "control-plane", "enroll.py")
    if not os.path.isfile(enroll_script):
        return False, f"Missing {enroll_script}"

    with tempfile.TemporaryDirectory(prefix="zeta-verify-ca-") as tmpdir:
        # 3a. Mint single-use join token
        status, resp = http_json(
            f"{ca_url.rstrip('/')}/ca/v1/tokens",
            method="POST",
            body={"service": "audit-probe-service", "ttl_hours": 24},
            admin_token=admin_token,
        )
        if status != 200 or not resp.get("token"):
            return False, f"Mint token failed (HTTP {status}): {resp}"
        token = resp["token"]

        # 3b. Enroll locally (private key generated locally)
        enr = run_cmd([
            sys.executable, enroll_script,
            "--token", token,
            "--ca-url", ca_url,
            "--out", tmpdir,
            "--name", "audit-probe-service",
        ], cwd=repo_root)
        if enr.returncode != 0:
            return False, f"enroll.py failed: {enr.stderr or enr.stdout}"

        # 3c. Replay same token -> MUST fail with 401 Unauthorized
        replay = run_cmd([
            sys.executable, enroll_script,
            "--token", token,
            "--ca-url", ca_url,
            "--out", tmpdir,
            "--name", "audit-probe-replay",
        ], cwd=repo_root)
        if replay.returncode == 0 or "401" not in (replay.stderr + replay.stdout):
            return False, f"Token replay was not blocked with 401: rc={replay.returncode} out={replay.stderr}"

        # 3d. Present freshly signed 24h SVID to Gateway -> mTLS succeeds, PBAC enforces 403 Deny-by-Default
        gw_status, gw_body = mTLS_request(
            gw, tmpdir, "GET", "/orders/list",
            cert_name="audit-probe-service", cert_dir_override=tmpdir
        )
        if gw_status != 403:
            return False, f"Enrolled SVID gateway check expected 403 Deny-by-Default, got {gw_status} ({gw_body})"

        return True, "Token minted -> local CSR signed -> replay blocked (401) -> Gateway mTLS + PBAC (403)"


def verify_pillar_4_control_and_killswitch(gw, ctrl_url, certs_dir, admin_token):
    # 4a. Unauthenticated control request -> 401
    st_unauth, _ = http_json(f"{ctrl_url.rstrip('/')}/api/v1/mode", method="POST", body={"mode": "learning"}, admin_token=None)
    if st_unauth != 401:
        return False, f"Unauthenticated POST /api/v1/mode expected 401, got {st_unauth}"

    # 4b. Authenticated 1-click revoke frontend-service -> 403
    st_rev, _ = http_json(
        f"{ctrl_url.rstrip('/')}/api/v1/revoke",
        method="POST",
        body={"identity": "frontend-service", "action": "revoke"},
        admin_token=admin_token,
    )
    if st_rev != 200:
        return False, f"Revoke call failed: HTTP {st_rev}"

    blocked_st, blocked_body = mTLS_request(gw, certs_dir, "GET", "/orders/list", cert_name="frontend-service")
    if blocked_st != 403:
        return False, f"Revoked frontend-service expected 403, got {blocked_st} ({blocked_body})"

    # 4c. Authenticated unrevoke frontend-service -> 200 OK
    st_unrev, _ = http_json(
        f"{ctrl_url.rstrip('/')}/api/v1/revoke",
        method="POST",
        body={"identity": "frontend-service", "action": "unrevoke"},
        admin_token=admin_token,
    )
    if st_unrev != 200:
        return False, f"Unrevoke call failed: HTTP {st_unrev}"

    restored_st, restored_body = mTLS_request(gw, certs_dir, "GET", "/orders/list", cert_name="frontend-service")
    if restored_st != 200:
        return False, f"Restored frontend-service expected 200 OK, got {restored_st} ({restored_body})"

    return True, "Unauth Control -> 401; Kill-Switch Revoke -> immediate 403; Unrevoke -> 200 OK"


def verify_pillar_5_learning_mode(gw, ctrl_url, certs_dir, admin_token):
    # 5a. Switch to learning mode
    st_learn, _ = http_json(
        f"{ctrl_url.rstrip('/')}/api/v1/mode",
        method="POST",
        body={"mode": "learning"},
        admin_token=admin_token,
    )
    if st_learn != 200:
        return False, f"Failed switching to learning mode: HTTP {st_learn}"

    # 5b. Send unmapped orders-service -> /payments/balance -> allowed as SHADOW_DENY
    shadow_st, shadow_body = mTLS_request(gw, certs_dir, "GET", "/payments/balance", cert_name="orders-service")
    if shadow_st != 200:
        return False, f"Expected SHADOW_DENY passthrough (200) in learning mode, got {shadow_st} ({shadow_body})"

    # 5c. Check /api/v1/status reports orders-service -> /payments/ in discovered_rules
    st_status, status_data = http_json(f"{ctrl_url.rstrip('/')}/api/v1/status")
    if st_status != 200:
        return False, f"GET /api/v1/status failed: HTTP {st_status}"

    disc = status_data.get("discovered_rules") or []
    found_disc = any(
        "orders-service" in (r.get("Identity") or r.get("identity") or "")
        and (r.get("PathPrefix") or r.get("path_prefix")) == "/payments/"
        for r in disc
    )
    if not found_disc:
        return False, f"Expected orders-service -> /payments/ in discovered_rules, got {disc}"

    # 5d. Switch back to enforce mode -> blocked with 403
    st_enf, _ = http_json(
        f"{ctrl_url.rstrip('/')}/api/v1/mode",
        method="POST",
        body={"mode": "enforce"},
        admin_token=admin_token,
    )
    if st_enf != 200:
        return False, f"Failed switching back to enforce mode: HTTP {st_enf}"

    enf_st, _ = mTLS_request(gw, certs_dir, "GET", "/payments/balance", cert_name="orders-service")
    if enf_st != 403:
        return False, f"Expected 403 after restoring enforce mode, got {enf_st}"

    return True, "Learning SHADOW_DENY -> 200 + Discovered Rule captured -> Enforce Rollback -> 403"


def verify_pillar_6_ledger(ctrl_url, skip_docker, token):
    st, _ = http_json(f"{ctrl_url.rstrip('/')}/api/v1/audit/verify", method="POST", body={}, admin_token=token)
    if st != 200:
        return False, "Explicit ledger verification failed"
    st, data = http_json(f"{ctrl_url.rstrip('/')}/api/v1/status")
    if st != 200:
        return False, f"Status API unavailable: HTTP {st}"
    ledger = data.get("ledger", {})
    if not ledger.get("intact") or int(ledger.get("verified_records", 0)) <= 0:
        return False, f"Ledger failed status check: {ledger}"

    blocks = ledger.get("verified_records", 0)
    latest_hash = (ledger.get("latest_hash") or "")[:12]

    if not skip_docker:
        ver_res = run_cmd(["docker", "exec", os.getenv("ZS_PREFIX", "zeta")+"-gateway", "/app/verifyaudit", "-file", "/app/logs/audit.log.jsonl"])
        if ver_res.returncode != 0:
            return False, f"/app/verifyaudit inside container failed: {ver_res.stdout} {ver_res.stderr}"

    return True, f"SHA-256 chain 100% intact ({blocks} blocks verified, tip {latest_hash}...)"


def main():
    parser = argparse.ArgumentParser(description="ZetaShield V2.4 1-Command Master Enterprise Verifier")
    parser.add_argument("--skip-docker", action="store_true", help="Skip local docker exec isolation checks (for Cloud VPS runs)")
    args = parser.parse_args()

    repo_root = resolve_repo_root()
    certs_dir = resolve_certs_dir(repo_root)
    gw_url = os.environ.get("ZS_GATEWAY_URL", "https://127.0.0.1:8443")
    ctrl_url = os.environ.get("ZS_CONTROL_URL", "http://127.0.0.1:8444")
    ca_url = os.environ.get("ZS_CA_URL", "http://127.0.0.1:8445")
    from setup import settings, ROOT
    admin_token = os.environ.get("ZS_ADMIN_TOKEN") or settings(ROOT / ".env").get("ZS_ADMIN_TOKEN")
    if not admin_token:
        raise SystemExit("Missing admin token. Use a disposable test deployment.")
    _, initial = http_json(f"{ctrl_url.rstrip('/')}/api/v1/status")
    if initial.get("mode") != "enforce" or initial.get("revoked_identities"):
        raise SystemExit("Use a fresh disposable test deployment in Enforce without existing revocations.")

    print(f"\n{BOLD}{CYAN}╔══════════════════════════════════════════════════════════════════════════════╗{RESET}")
    print(f"{BOLD}{CYAN}║       ZetaShield V2.4 Enterprise — 6-Pillar Master Security Verifier         ║{RESET}")
    print(f"{BOLD}{CYAN}╚══════════════════════════════════════════════════════════════════════════════╝{RESET}")
    print(f"  Gateway URL : {gw_url}")
    print(f"  Control URL : {ctrl_url}")
    print(f"  Micro-CA URL: {ca_url}")
    print(f"  Certs Dir   : {certs_dir}")
    print(f"  Docker Mode : {'REMOTE (--skip-docker)' if args.skip_docker else 'LOCAL COMPOSE'}\n")

    pillars = [
        ("Pillar 1: 7-Test mTLS & PBAC Matrix", lambda: verify_pillar_1(gw_url, certs_dir)),
        ("Pillar 2: 3-Layer Isolation & Hop-2 HMAC", lambda: verify_pillar_2_isolation(args.skip_docker)),
        ("Pillar 3: Micro-CA Enrollment & Anti-Replay", lambda: verify_pillar_3_micro_ca(repo_root, gw_url, ca_url, admin_token)),
        ("Pillar 4: Control Plane Auth & 1-Click Kill-Switch", lambda: verify_pillar_4_control_and_killswitch(gw_url, ctrl_url, certs_dir, admin_token)),
        ("Pillar 5: Learning Mode Discovery & Enforce Reset", lambda: verify_pillar_5_learning_mode(gw_url, ctrl_url, certs_dir, admin_token)),
        ("Pillar 6: Cryptographic SHA-256 Ledger Integrity", lambda: verify_pillar_6_ledger(ctrl_url, args.skip_docker, admin_token)),
    ]

    results = []
    all_ok = True

    try:
        for title, fn in pillars:
            ok, msg = fn()
            results.append((title, ok, msg))
            if ok is False:
                all_ok = False
    finally:
        # Safety invariant: always restore enforce mode & unrevoke frontend-service
        try:
            http_json(f"{ctrl_url.rstrip('/')}/api/v1/mode", method="POST", body={"mode": "enforce"}, admin_token=admin_token)
            http_json(f"{ctrl_url.rstrip('/')}/api/v1/revoke", method="POST", body={"identity": "frontend-service", "action": "unrevoke"}, admin_token=admin_token)
        except Exception:
            pass

    print(f"{BOLD}VERIFICATION SCORECARD{RESET}")
    print("=" * 80)
    for title, ok, msg in results:
        if ok is True:
            badge = f"{GREEN}{BOLD}[PASS]{RESET}"
        elif ok is None:
            badge = f"{YELLOW}{BOLD}[SKIP]{RESET}"
        else:
            badge = f"{RED}{BOLD}[FAIL]{RESET}"
        print(f"  {badge} {BOLD}{title}{RESET}")
        print(f"         {msg}")
    print("=" * 80)

    if all_ok:
        print(f"{GREEN}{BOLD}✅ Requested checks complete. Review individual results and skips above.{RESET}\n")
        sys.exit(0)
    else:
        print(f"{RED}{BOLD}❌ ENTERPRISE VERIFICATION FAILED — Inspect failed pillar(s) above.{RESET}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
