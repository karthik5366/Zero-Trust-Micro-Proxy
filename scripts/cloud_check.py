"""Read-only public mTLS demonstration. Never changes policy or credentials."""
import argparse
import http.client
from ipaddress import IPv4Address
import json
from pathlib import Path
import ssl
import time


def check(address, pki):
    cases = [
        ("frontend-service", "/orders/list?limit=1", 200, "orders-api"),
        ("orders-service", "/payments/balance", 403, None),
        ("payments-service", "/payments/balance?currency=INR", 200, "payments-api"),
    ]
    passed = True
    for name, path, expected, service in cases:
        ctx = ssl.create_default_context(cafile=str(pki / "ca.pem"))
        ctx.load_cert_chain(str(pki / (name + ".pem")), str(pki / (name + "-key.pem")))
        conn = http.client.HTTPSConnection(address, 8443, context=ctx, timeout=6)
        try:
            conn.connect()
            tls = conn.sock.version()
            expiry = conn.sock.getpeercert()["notAfter"]
            start = time.perf_counter()
            conn.request("GET", path)
            response = conn.getresponse()
            body = response.read()
            elapsed = (time.perf_counter() - start) * 1000
            good = response.status == expected and (service is None or json.loads(body).get("service") == service)
            passed &= good
            print(f"{'PASS' if good else 'FAIL'}  {tls}  {name:18} GET {path:32} {response.status}  {elapsed:.1f} ms after handshake")
        except (OSError, http.client.HTTPException, ValueError) as exc:
            print(f"FAIL  {name} {path}  {exc}")
            passed = False
        finally:
            conn.close()
    if passed:
        print(f"CA and IP verified for {address}. Gateway certificate expires {expiry}.")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address", type=IPv4Address)
    parser.add_argument("--certs", type=Path, default=Path.home() / "vps-certs")
    args = parser.parse_args()
    raise SystemExit(0 if check(str(args.address), args.certs) else 1)
