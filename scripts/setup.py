"""Bootstrap a local Compose deployment or refresh only a gateway's public IP."""
import argparse
import ipaddress
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OPENSSL = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"


def ssl(*args):
    return subprocess.check_output([OPENSSL, *map(str, args)], env=dict(os.environ, MSYS_NO_PATHCONV="1"),
                                   stderr=subprocess.PIPE)


def atomic(target, content):
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def settings(path):
    if not path.exists():
        return {}
    return {k.strip(): v.strip().strip("'\"") for line in path.read_text(encoding="utf-8-sig").splitlines()
            if not line.lstrip().startswith("#") and "=" in line for k, v in [line.split("=", 1)]}


def update_env(path, changes):
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    rest = [line for line in lines if line.split("=", 1)[0].strip() not in changes]
    text = "\n".join(rest + [f"{k}={v}" for k, v in changes.items()]) + "\n"
    if not path.exists() or path.read_bytes() != text.encode():
        atomic(path, text.encode())


def pair(pki, name):
    cert, key = pki / f"{name}.pem", pki / f"{name}-key.pem"
    if cert.exists() != key.exists():
        raise RuntimeError(f"Incomplete {name} key pair. Restore the pair before continuing.")
    if cert.exists() and ssl("x509", "-in", cert, "-noout", "-pubkey") != ssl("pkey", "-in", key, "-pubout"):
        raise RuntimeError(f"Key mismatch for {name}. Restore a matching pair.")
    return cert, key


def prepare(directory=ROOT, ip=None, review=False):
    if ip:
        ip = str(ipaddress.IPv4Address(ip))
    directory.mkdir(exist_ok=True, parents=True)
    env = directory / ".env"
    old = settings(env)
    if not ip and old.get("ZS_EXTRA_SANS"):
        prefix, _, value = old["ZS_EXTRA_SANS"].partition(":")
        if prefix != "IP" or "," in value:
            raise ValueError("Custom SAN configuration requires manual certificate management.")
        ip = str(ipaddress.IPv4Address(value))
    changes = {k: secrets.token_hex(32) for k in ["ZS_ADMIN_TOKEN", "ZS_HMAC_SECRET"] if not old.get(k)}
    if ip:
        changes.update(ZS_EXTRA_SANS=f"IP:{ip}", ZS_GATEWAY_URL=f"https://{ip}:8443", ZS_BIND="0.0.0.0")
    if review:
        changes.update(ZS_PKI="./.review/certs", ZS_LOG_DIR="./.review/logs", ZS_PREFIX="zsr3",
                       ZS_BIND="127.0.0.1", ZS_PORT="28443", ZS_ADMIN_PORT="28444", ZS_CA_PORT="28445")
        (directory / "logs").mkdir(exist_ok=True)
    pki = directory / "certs"
    pki.mkdir(exist_ok=True)
    ca, signing = pair(pki, "ca")
    if not ca.exists() and any(pki.glob("*.pem")):
        raise RuntimeError("Missing root in a populated PKI. Restore the original CA.")
    with tempfile.TemporaryDirectory(dir=pki) as tmp:
        work = Path(tmp)
        key = work / "key"
        leaf = work / "leaf"
        if not ca.exists():
            ssl("req", "-new", "-x509", "-newkey", "rsa:3072", "-nodes", "-days", "3650",
                "-subj", "/CN=ZetaShield Root CA", "-addext", "basicConstraints=critical,CA:TRUE",
                "-addext", "keyUsage=critical,keyCertSign,cRLSign", "-keyout", key, "-out", leaf)
            atomic(signing, key.read_bytes())
            atomic(ca, leaf.read_bytes())
        ssl("verify", "-CAfile", ca, ca)
        for name in ["frontend-service", "orders-service", "payments-service", "proxy", "attacker"]:
            cert, private = pair(pki, name)
            cn = "frontend-service" if name == "attacker" else name
            san = f"URI:spiffe://zetashield.local/ns/default/sa/{cn}"
            if name == "proxy":
                san += ",DNS:localhost,DNS:gateway,DNS:zeta-gateway,IP:127.0.0.1"
                if ip:
                    san += ",IP:" + ip
            if cert.exists():
                # Never silently replace a workload's key or change its identity.
                renew = False
                try:
                    ssl("x509", "-in", cert, "-checkend", "86400", "-noout")
                    if name != "attacker":
                        ssl("verify", "-CAfile", ca, cert)
                    if name == "proxy":
                        for address in filter(None, ("127.0.0.1", ip)):
                            ssl("verify", "-CAfile", ca, "-verify_ip", address, cert)
                except subprocess.CalledProcessError:
                    if name not in ("proxy", "attacker"):
                        raise RuntimeError(f"{name} needs explicit renewal. Existing key was preserved.")
                    renew = True
                if not renew:
                    continue
                key = private
            else:
                key = work / (name + "-key")
                ssl("genrsa", "-out", key, "2048")
            if name == "attacker":
                ssl("req", "-x509", "-key", key, "-days", "90", "-subj", "/CN=" + cn,
                    "-addext", "subjectAltName=" + san, "-out", leaf)
            else:
                csr, ext = work / "csr", work / "ext"
                ssl("req", "-new", "-key", key, "-subj", "/CN=" + cn, "-out", csr)
                ext.write_text("subjectAltName=" + san + "\n", encoding="ascii")
                ssl("x509", "-req", "-in", csr, "-CA", ca, "-CAkey", signing,
                    "-set_serial", "0x" + secrets.token_hex(16), "-days", "90", "-extfile", ext, "-out", leaf)
                ssl("verify", "-CAfile", ca, leaf)
            if not private.exists():
                atomic(private, key.read_bytes())
            atomic(cert, leaf.read_bytes())
    gateway = pki / "gateway"
    gateway.mkdir(exist_ok=True)
    names = ("ca.pem", "proxy-key.pem", "proxy.pem")
    if any(path.name not in names or path.is_symlink() for path in gateway.iterdir()):
        raise RuntimeError("Unexpected file in gateway-only mount.")
    for name in names:
        dest = gateway / name
        if not dest.exists() or dest.read_bytes() != (pki / name).read_bytes():
            atomic(dest, (pki / name).read_bytes())
    if changes:
        update_env(env, changes)
    return settings(env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ip", help="Cloud server public IPv4. Enables public gateway ingress.")
    args = parser.parse_args()
    prepare(ip=args.ip)
    print("PKI and private environment ready. Run docker compose up --build -d.")
