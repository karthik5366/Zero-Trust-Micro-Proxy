#!/usr/bin/env python3
"""Deploy or refresh the four-service ZetaShield EC2 demo on Linux."""

import argparse
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import setup as bootstrap

IMDS = "169.254.169.254"
DEFAULTS = {"ZS_PKI": "./certs", "ZS_LOG_DIR": "./deploy/logs", "ZS_PREFIX": "zeta",
            "ZS_PORT": "8443", "ZS_ADMIN_PORT": "8444", "ZS_CA_PORT": "8445"}
CLIENTS = ("frontend-service", "orders-service", "payments-service", "attacker")


def public_ip(value):
    ip = ipaddress.IPv4Address(value.strip())
    if not ip.is_global or ip.is_multicast:
        raise ValueError("Expected a public IPv4 address.")
    return str(ip)


def metadata(method, path, headers):
    # http.client connects directly, never follows a redirect or uses a proxy.
    conn = http.client.HTTPConnection(IMDS, timeout=2)
    try:
        conn.request(method, "/latest/" + path, headers=headers)
        res = conn.getresponse()
        if res.status != 200:
            raise ConnectionError(f"Metadata returned HTTP {res.status}")
        value = res.read(4096).decode("ascii").strip()
        if not value:
            raise ConnectionError("Empty metadata response")
        return value
    finally:
        conn.close()


def current_ip(requested):
    manual = public_ip(requested) if requested is not None else None
    try:
        token = metadata("PUT", "api/token", {"X-aws-ec2-metadata-token-ttl-seconds": "60"})
        address = public_ip(metadata("GET", "meta-data/public-ipv4", {"X-aws-ec2-metadata-token": token}))
    except (OSError, http.client.HTTPException):
        if manual is None:
            raise RuntimeError("IMDSv2 unavailable. Check the current address in EC2, then pass --ip.")
        print("IMDSv2 unavailable. Using the operator-supplied IPv4 address.")
        return manual
    if manual is not None and manual != address:
        raise RuntimeError("Explicit IP differs from EC2 metadata. Check the instance before continuing.")
    return address


def compose(*args):
    subprocess.run(["docker", "compose", "--env-file", ".env", "-f", "docker-compose.yml", *args],
                   cwd=ROOT, check=True)


def settings():
    values = bootstrap.settings(ROOT / ".env")
    for key, standard in DEFAULTS.items():
        if values.get(key, standard) != standard:
            raise RuntimeError(f"Custom {key} requires a separate deployment plan.")
    if not all(values.get(key) for key in ("ZS_ADMIN_TOKEN", "ZS_HMAC_SECRET")):
        raise RuntimeError("Restore the private .env with both original secrets before deployment.")
    old_san = values.get("ZS_EXTRA_SANS")
    if old_san:
        if not old_san.startswith("IP:"):
            raise RuntimeError("Automatic refresh supports only one public IP SAN.")
        ipaddress.IPv4Address(old_san[3:])
    return values


def immutable_files():
    # Only the gateway leaf and its dedicated mount projection are refreshed.
    pki = ROOT / "certs"
    files = ("ca.pem", "ca-key.pem", "proxy-key.pem") + tuple(
        name + suffix for name in CLIENTS for suffix in (".pem", "-key.pem"))
    for name in files:
        path = pki / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError(f"Restore the original {name} before refreshing.")
    return {name: hashlib.sha256((pki / name).read_bytes()).digest() for name in files}


def preflight(initialize, refresh_only):
    env = ROOT / ".env"
    pki = ROOT / "certs"
    if any(path.is_symlink() for path in (env, pki, pki / "gateway", pki / "proxy.pem")):
        raise RuntimeError("Refusing linked configuration paths.")
    if initialize:
        if env.exists() or any(pki.rglob("*.pem")):
            raise RuntimeError("--initialize is only for a fresh checkout with no credentials or .env.")
        return {}, {}
    before = settings()
    if refresh_only and before.get("ZS_BIND") != "0.0.0.0":
        raise RuntimeError("Perform the initial cloud deployment before a refresh.")
    snapshot = immutable_files()
    for name in ("ca", "proxy", *CLIENTS):
        cert, _ = bootstrap.pair(pki, name)
        if not cert.exists():
            raise RuntimeError(f"Restore the original {name} certificate and key.")
        if name in CLIENTS:
            # setup.py also maintains the local negative fixture. Never let a
            # boot-time update silently replace it or any real client leaf.
            bootstrap.ssl("x509", "-in", cert, "-checkend", "86400", "-noout")
            if name != "attacker":
                bootstrap.ssl("verify", "-CAfile", pki / "ca.pem", cert)
    return before, snapshot


def check_config(address, before, snapshot):
    values = settings()
    expected = {"ZS_BIND": "0.0.0.0", "ZS_EXTRA_SANS": "IP:" + address,
                "ZS_GATEWAY_URL": f"https://{address}:8443"}
    if any(values.get(k) != v for k, v in expected.items()):
        raise RuntimeError("Cloud settings do not match the selected public IPv4 address.")
    if any(values.get(k) != v for k, v in before.items() if k not in expected):
        raise RuntimeError("Unrelated settings changed. Restore the private backup.")
    if snapshot and snapshot != immutable_files():
        raise RuntimeError("Unexpected change to an existing workload, root or key. Restore the backup.")
    pki = ROOT / "certs"
    mount = pki / "gateway"
    names = {"proxy-key.pem", "proxy.pem", "ca.pem"}
    if {path.name for path in mount.iterdir()} != names:
        raise RuntimeError("Unexpected gateway credential mount.")
    for name in names:
        src = mount / name
        if src.is_symlink() or src.read_bytes() != (pki / name).read_bytes():
            raise RuntimeError("Mismatched gateway mount.")
    bootstrap.ssl("verify", "-CAfile", pki / "ca.pem", "-purpose", "sslserver",
                  "-verify_ip", address, mount / "proxy.pem")


def get_local(port, path):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", path)
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"{path} returned HTTP {res.status}")
        return json.loads(res.read())
    finally:
        conn.close()


def verified_orders(address):
    # Check the public SAN on the actual running listener without relying on
    # public-IP hairpin routing. External reachability is a separate check.
    pki = ROOT / "certs"
    ctx = ssl.create_default_context(cafile=str(pki / "ca.pem"))
    ctx.load_cert_chain(str(pki / "frontend-service.pem"), str(pki / "frontend-service-key.pem"))
    expected = ssl.PEM_cert_to_DER_cert((pki / "proxy.pem").read_text(encoding="ascii"))
    conn = http.client.HTTPSConnection(address, 8443, timeout=4, context=ctx)
    try:
        with socket.create_connection(("127.0.0.1", 8443), timeout=4) as sock:
            conn.sock = ctx.wrap_socket(sock, server_hostname=address)
            if conn.sock.getpeercert(binary_form=True) != expected:
                raise RuntimeError("Gateway has not yet loaded the selected leaf.")
            conn.request("GET", "/orders/list?limit=1")
            res = conn.getresponse()
            if res.status != 200 or json.loads(res.read()).get("service") != "orders-api":
                raise RuntimeError(f"Unexpected Orders response, HTTP {res.status}. Check policy and identity.")
    finally:
        conn.close()


def ready(address):
    end = time.monotonic() + 45
    while True:
        try:
            if get_local(8445, "/ca/v1/health").get("status") != "ok":
                raise RuntimeError("CA unavailable.")
            status = get_local(8444, "/api/v1/status")
            if status.get("mode") != "enforce" or status.get("ledger", {}).get("intact") is not True:
                raise RuntimeError("Inspect policy mode and audit health. Current rules were left in place.")
            verified_orders(address)
            print(f"On-host mTLS OK, public SAN {address}, Enforce, CA healthy, Orders HTTP 200.")
            return
        except (OSError, http.client.HTTPException, ValueError, RuntimeError):
            if time.monotonic() >= end:
                raise
            time.sleep(2)


def run(args):
    if any(k.startswith(("ZS_", "COMPOSE_")) for k in os.environ):
        raise RuntimeError("Use a clean shell without exported ZS_* or COMPOSE_* overrides.")
    address = current_ip(args.ip)
    before, snapshot = preflight(args.initialize, args.refresh_only or args.check)
    if not args.check:
        if not args.refresh_only:
            compose("version")
        subprocess.run([sys.executable, "-I", "scripts/setup.py", "--ip", address], cwd=ROOT, check=True)
    check_config(address, before, snapshot)
    if not args.refresh_only and not args.check:
        compose("config", "--quiet")
        compose("up", "-d", "--build")
    ready(address)
    if not args.refresh_only:
        compose("exec", "-T", "gateway", "/app/verifyaudit", "-file", "/app/logs/audit.log.jsonl")
    print("Verify a separate public mTLS request from the presentation laptop.")


def main():
    import fcntl  # Linux deployment only
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", help="Explicit public IPv4. Default is EC2 IMDSv2 discovery.")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--initialize", action="store_true", help="Generate a new root on a fresh host.")
    choice.add_argument("--refresh-only", action="store_true", help="Refresh an existing cloud deployment without Docker commands.")
    choice.add_argument("--check", action="store_true", help="Verify an existing deployment without changing its configuration.")
    args = parser.parse_args()
    os.umask(0o077)
    fd = os.open(ROOT / "deploy", os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args)
    except BlockingIOError:
        sys.exit("Another deployment or IP refresh is running.")
    except (OSError, ValueError, RuntimeError, http.client.HTTPException, subprocess.SubprocessError) as exc:
        sys.exit(f"Cloud check failed. {exc}")
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
