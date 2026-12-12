#!/usr/bin/env python3
"""Enroll a workload or renew into a separate, verified credential directory."""

import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request


PREFIX = "spiffe://zetashield.local/ns/default/sa/"


def find_openssl():
    candidates = [shutil.which("openssl")]
    if sys.platform == "win32":
        candidates.extend([r"C:\Program Files\Git\usr\bin\openssl.exe",
                           r"C:\Program Files\Git\mingw64\bin\openssl.exe"])
    for path in candidates:
        if path and "WindowsApps" not in path and os.path.isfile(path):
            return path
    raise ValueError("Install OpenSSL or Git for Windows first.")


def openssl(*args, data=None):
    result = subprocess.run(
        [find_openssl(), *map(str, args)], input=data, capture_output=True, timeout=20,
        env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    if result.returncode:
        raise ValueError(f"OpenSSL {args[0]} failed. Check the key, certificate and trust root.")
    return result.stdout


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def exchange(url, payload):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None:
        raise ValueError("A valid CA HTTP or HTTPS address is required.")
    if parts.scheme == "http" and parts.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Use a local SSH tunnel for HTTP or a trusted HTTPS endpoint.")
    endpoint = "sign" if "token" in payload else "renew"
    request = urllib.request.Request(
        f"{url.rstrip('/')}/ca/v1/{endpoint}", data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    # Keep the join token out of HTTP proxy logs and redirect requests.
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with client.open(request, timeout=10) as response:
        return json.loads(response.read(128 * 1024))


def check_name(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", name) or name.lower() == "ca":
        raise ValueError("Use a workload name of 1–63 letters, digits, underscores or hyphens.")
    return name


def der(pem):
    if pem.count("-----BEGIN") != 1 or pem.count("-----END") != 1:
        raise ValueError("Expected a single certificate.")
    return ssl.PEM_cert_to_DER_cert(pem.strip())


def verify_pair(cert, key, ca, name):
    # Local key must correspond to the leaf, which must also be valid for client use.
    ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_cert_chain(cert, key, password="")
    openssl("verify", "-purpose", "sslclient", "-trusted", ca, cert)
    sans = openssl("x509", "-in", cert, "-noout", "-ext", "subjectAltName").decode()
    if re.findall(r"URI:([^\s,]+)", sans) != [PREFIX + name]:
        raise ValueError("Unexpected service identity on leaf certificate.")


def renewal_payload(source, name, csr):
    cert = source / (name + ".pem")
    key = source / (name + "-key.pem")
    verify_pair(cert, key, source / "ca.pem", name)
    pem = cert.read_text(encoding="ascii")
    msg = (b"zetashield-renew-v1\n" + hashlib.sha256(der(pem)).digest()
           + hashlib.sha256(openssl("req", "-outform", "DER", data=csr)).digest())
    proof = openssl("dgst", "-sha256", "-sign", key, data=msg)
    return {"current_cert_pem": pem, "proof_b64": base64.b64encode(proof).decode("ascii")}


def publish(bundle, dest, name):
    # Fresh folders (always required for renewal) are published in one rename.
    # Existing folders may hold several other credentials. Only create new names.
    if not dest.exists():
        bundle.rename(dest)
        return
    created = []
    try:
        names = [name + "-key.pem", name + ".pem"]
        if not (dest / "ca.pem").exists():
            names.insert(0, "ca.pem")
        elif der((dest / "ca.pem").read_text(encoding="ascii")) != der((bundle / "ca.pem").read_text(encoding="ascii")):
            raise ValueError("This output directory trusts a different CA.")
        for filename in names:
            target = dest / filename
            os.link(bundle / filename, target)
            created.append(target)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def run(args):
    if args.name:
        check_name(args.name)
    source = Path(args.out).absolute()
    dest = Path(args.destination).absolute() if args.renew else source
    if args.renew and dest.exists():
        raise ValueError("Choose a new directory for the renewed pair.")
    if args.name and any((dest / (args.name + ext)).exists() for ext in (".pem", "-key.pem")):
        raise ValueError("A credential with this name already exists. Use a new directory.")
    dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix=".zs-enroll-", dir=dest.parent) as tmp:
        bundle = Path(tmp) / "bundle"
        bundle.mkdir(mode=0o700)
        key = bundle / "new.key"
        openssl("genrsa", "-out", key, "2048")
        key.chmod(0o600)
        csr = openssl("req", "-new", "-batch", "-key", key, "-subj", "/CN=zetashield-workload")
        if args.renew:
            payload = renewal_payload(source, args.name, csr)
        else:
            token = getpass.getpass("Join token: ") if args.token == "-" else args.token
            payload = {"token": token.strip()}
        payload["csr_pem"] = csr.decode("ascii")
        result = exchange(args.ca_url, payload)
        name = check_name(result["service"])
        if (args.name and name != args.name) or result["spiffe_id"] != PREFIX + name:
            raise ValueError("CA returned a different workload identity.")
        root = der(result["ca_pem"])
        trust = source / "ca.pem"
        if (args.renew or trust.exists()) and root != der(trust.read_text(encoding="ascii")):
            raise ValueError("CA response differs from the local trust root.")
        if args.trust_ca and root != der(Path(args.trust_ca).read_text(encoding="ascii")):
            raise ValueError("CA response differs from the pinned trust root.")
        ca = bundle / "ca.pem"
        ca.write_text(result["ca_pem"], encoding="ascii")
        cert = bundle / (name + ".pem")
        der(result["cert_pem"])
        cert.write_text(result["cert_pem"], encoding="ascii")
        verify_pair(cert, key, ca, name)
        key.rename(bundle / (name + "-key.pem"))
        publish(bundle, dest, name)
    print(f"Verified {PREFIX}{name} in {dest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    method = parser.add_mutually_exclusive_group(required=True)
    method.add_argument("--token", help="Single-use join token. Use - for a hidden prompt.")
    method.add_argument("--renew", action="store_true", help="Authenticate renewal with the current key.")
    parser.add_argument("--ca-url", default=os.environ.get("ZS_CA_URL", "http://127.0.0.1:8445"))
    parser.add_argument("--out", default=".", help="Enrollment directory or existing credentials for renewal.")
    parser.add_argument("--destination", help="New, unused directory for the renewed credentials.")
    parser.add_argument("--name", default="", help="Expected service name, required for renewal.")
    parser.add_argument("--trust-ca", help="Optional independently provisioned root CA file.")
    args = parser.parse_args()
    if args.renew and (not args.name or not args.destination):
        parser.error("--renew requires --name and --destination")
    if args.destination and not args.renew:
        parser.error("--destination is only used with --renew")
    try:
        run(args)
    except urllib.error.HTTPError as e:
        print(f"[ERROR] Micro-CA returned HTTP {e.code}", file=sys.stderr)
        return 1
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        print(f"[ERROR] Enrollment failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
