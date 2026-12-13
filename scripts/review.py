"""Isolated, repeatable ZetaShield Review 3 deployment. Python 3.10+."""
import argparse
import datetime as dt
import http.server
import json
import os
import secrets
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

from setup import ROOT, prepare, settings
from verify_enterprise import http_json, mTLS_request

LAB = ROOT / ".review"
CONTROL = "http://127.0.0.1:28444"
CA = "http://127.0.0.1:28445"
GATEWAY = "https://127.0.0.1:28443"
ORIGIN = "http://127.0.0.1:18446"
READER = "summary-reader"
TARGETS = ["/docs/", "/api/v1/status/buildinfo", "/v2/_catalog?n=1",
           "/api/v1/status/runtimeinfo", "/orders/list?limit=10", "/payments/balance?currency=INR"]
BASE = (ROOT / "deploy/policy.docker.yaml").read_text().replace(
    "routes:\n", "routes:\n    /docs/: http://docs:80\n    /api/: http://metrics:9090\n    /v2/: http://registry:5000\n")
GRANT = BASE.rstrip() + "\n" + "".join(
    f"    - identity: spiffe://zetashield.local/ns/default/sa/{READER}\n"
    f"      path_prefix: {path.split('?')[0]}\n      methods: [GET]\n" for path in TARGETS[:3])
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ZS_", "COMPOSE_"))}
ENV.update(NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost", PYTHONUTF8="1")
os.environ.update(NO_PROXY=ENV["NO_PROXY"], no_proxy=ENV["no_proxy"])


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def compose(*args):
    sp.run(["docker", "compose", "--progress", "quiet", "-p", "zsreview", "--env-file", ".review/.env",
            "-f", "docker-compose.yml", "-f", "review/compose.yaml", *args], env=ENV, check=True, cwd=ROOT)


def wait():
    for _ in range(60):
        try:
            if http_json(CONTROL + "/api/v1/status", timeout=2)[0] == 200 and http_json(CA + "/ca/v1/health", timeout=2)[0] == 200:
                return
        except OSError:
            pass
        time.sleep(.5)
    raise RuntimeError("Gateway or CA readiness failed. Check docker logs zsr3-gateway and zsr3-ca.")


def api(action, body=None, expected=200):
    code, result = http_json(CONTROL + "/api/v1/" + action, method="GET" if body is None else "POST",
                             body=body, admin_token=settings(LAB / ".env")["ZS_ADMIN_TOKEN"])
    require(code == expected, f"{action} returned HTTP {code}, expected {expected}")
    return result


def publish(grant=False):
    current = api("policy")
    api("policy", {"yaml": GRANT if grant else BASE, "base_revision": current["policy_revision"]})


def revoke(active):
    api("revoke", {"action": "revoke" if active else "unrevoke", "identity": READER})


def enroll():
    code, value = http_json(CA + "/ca/v1/tokens", method="POST", body={"service": READER, "ttl_hours": 24},
                            admin_token=settings(LAB / ".env")["ZS_ADMIN_TOKEN"])
    require(code == 200, f"Could not mint reviewer credential ({code})")
    # This lab only ever activates the completed credential after successful enrollment.
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        r = sp.run([sys.executable, "control-plane/enroll.py", "--ca-url", CA, "--token", value["token"],
                    "--trust-ca", str(LAB / "certs/ca.pem"),
                    "--name", READER, "--out", tmp], env=ENV, cwd=ROOT, capture_output=True)
        require(r.returncode == 0, "Enrollment failed. Check OpenSSL and the CA.")
        for name in [READER + ".pem", READER + "-key.pem", "ca.pem"]:
            require((Path(tmp) / name).is_file(), "Incomplete enrollment")
        # Only this single-threaded lab reads this transient pair.
        for name in [READER + ".pem", READER + "-key.pem"]:
            os.replace(Path(tmp) / name, LAB / "certs" / name)


def request(who, index, expected=None):
    require(who in [READER, "frontend-service", "orders-service", "payments-service"], "Unknown workload")
    require(type(index) is int and 0 <= index < len(TARGETS), "Unknown route")
    start = time.perf_counter()
    code, body = mTLS_request(GATEWAY, str(LAB / "certs"), "GET", TARGETS[index], who)
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    if expected is not None:
        require(code == expected, f"{who} {TARGETS[index]} returned {code}, expected {expected}")
    if code == 200:
        checks = [lambda: "Reporting guide" in body, lambda: json.loads(body)["data"]["version"] == "3.5.0",
                  lambda: json.loads(body)["repositories"] == [], lambda: json.loads(body)["status"] == "success",
                  lambda: json.loads(body)["service"] == "orders-api", lambda: json.loads(body)["service"] == "payments-api"]
        require(checks[index](), "Unexpected service response")
    require(isinstance(code, int), "Could not complete the verified TLS request. Re-enroll or check the gateway.")
    return {"status": code, "workload": who, "path": TARGETS[index], "ms": elapsed, "body": body[:350]}


def reset():
    api("mode", {"mode": "enforce"})
    revoke(False)
    publish(False)


def status():
    data = api("status")
    count = sum(r["Identity"].split("/")[-1] == READER for r in data["rules"])
    return {"access": f"{count} reader rules" if count else "No reader rules", "mode": data["mode"], "rules": len(data["rules"]), "revision": data["policy_revision"],
            "revoked": any(x.split("/")[-1] == READER for x in data["revoked_identities"] or []),
            "ledger": data["ledger"], "paths": TARGETS}


def verify():
    reset()
    env = dict(ENV, **settings(LAB / ".env"))
    env.update(ZS_GATEWAY_URL=GATEWAY, ZS_CA_URL=CA, ZS_CONTROL_URL=CONTROL, ZS_CERTS_DIR=str(LAB / "certs"))
    sp.run([sys.executable, "-u", "scripts/verify_enterprise.py"], cwd=ROOT, env=env, check=True)
    compose("exec", "-T", "gateway", "sh", "-ec",
            "test ! -e /etc/zetashield/certs/ca-key.pem && test $(ls /etc/zetashield/certs | wc -l) = 3")
    enroll()
    events = []
    def check(who, index, code):
        event = request(who, index, code)
        event.pop("body")
        events.append(event)
        print(f"  {code}   {who:18}  {TARGETS[index]}", flush=True)
    try:
        print("Validate real services and remove grants")
        initial = api("policy")
        for i in range(3):
            check(READER, i, 403)
        publish(True)
        api("policy", {"yaml": BASE, "base_revision": initial["policy_revision"]}, expected=409)
        for i in range(3):
            check(READER, i, 200)
            check("orders-service", i, 403)
        check(READER, 3, 403)
        publish(False)
        for i in range(3):
            check(READER, i, 403)
        print("Validate request-target signatures and cross-service policy")
        for i in (4, 5):
            check("frontend-service", i, 200)
        check("orders-service", 5, 403)
        print("Promote in temporary Learning, enforce, revoke, restart")
        api("mode", {"mode": "learning"})
        check(READER, 0, 200)
        api("policy/approve", {"identity": READER, "path_prefix": "/docs/", "methods": ["GET"]})
        api("mode", {"mode": "enforce"})
        check(READER, 0, 200)
        revoke(True)
        check(READER, 0, 403)
        revision = status()["revision"]
        compose("restart", "gateway", "ca-server")
        wait()
        restored = status()
        require(restored["mode"] == "enforce" and restored["revoked"] and restored["revision"] == revision,
                "Policy revision, revocation or mode changed on restart")
        check(READER, 0, 403)
        revoke(False)
        check(READER, 0, 200)
        check(READER, 1, 403)
    finally:
        reset()
    api("audit/verify", {})
    final = status()
    require(final["ledger"]["intact"] and final["mode"] == "enforce" and not final["revoked"], "Final state failed")
    compose("exec", "-T", "gateway", "/app/verifyaudit", "-file", "/app/logs/audit.log.jsonl")
    report = {"utc": dt.datetime.now(dt.timezone.utc).isoformat(), "checks": events, "services": 13,
              "restart": True, "stale_edit": 409, "status": final}
    (LAB / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"PASS  {len(events)} HTTP decisions, stale edit, isolated key mount, restart and ledger.")


def serve(open_browser=False):
    token = secrets.token_urlsafe(32)
    class LabHandler(http.server.BaseHTTPRequestHandler):
        def send(self, code, content, mime="application/json"):
            body = content if isinstance(content, bytes) else json.dumps(content).encode()
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'nonce-" + token + "'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def valid(self):
            return self.headers.get("Host") == ORIGIN[7:]

        def do_GET(self):
            if not self.valid() or self.path != "/":
                return self.send(404, {})
            page = (ROOT / "review/lab.html").read_bytes().replace(b"__NONCE__", token.encode())
            self.send(200, page, "text/html; charset=utf-8")

        def do_POST(self):
            if not (self.valid() and self.path == "/run" and self.headers.get("Origin") == ORIGIN and
                    self.headers.get("X-Lab") == token and self.headers.get("Content-Type") == "application/json"):
                return self.send(403, {})
            try:
                size = int(self.headers.get("Content-Length", 0))
                require(0 < size < 1024, "Invalid request size")
                data = json.loads(self.rfile.read(size))
                commands = {"status": lambda: None, "enroll": enroll, "reset": reset, "grant": lambda: publish(True),
                            "remove": lambda: publish(False), "revoke": lambda: revoke(True), "restore": lambda: revoke(False),
                            "verify": lambda: api("audit/verify", {})}
                action = data["action"]
                result = None
                if action == "request":
                    result = request(data["who"], data["target"])
                else:
                    commands[action]()
                self.send(200, {"state": status(), "event": result})
            except Exception as e:
                self.send(400, {"error": str(e) if type(e) is RuntimeError else "Unable to complete the action. Check the local deployment."})

    print("Access lab    " + ORIGIN + "/\nConsole       " + CONTROL + "/?lab=1&caPort=28445")
    print("Press Ctrl+C to close this window. Use python scripts/review.py down to stop the containers.", flush=True)
    with http.server.HTTPServer(("127.0.0.1", 18446), LabHandler) as server:
        if open_browser:
            import webbrowser
            webbrowser.open(ORIGIN + "/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["demo", "verify", "up", "down", "bench", "serve"])
    parser.add_argument("--offline", action="store_true", help="Use only locally cached images, without rebuilding.")
    parser.add_argument("--open", action="store_true", help="Open the lab in your browser once it is listening.")
    args = parser.parse_args()
    if args.action == "down":
        compose("down", "--timeout", "5")
        return
    if args.action in ("demo", "serve"):
        # Avoid resetting a live lab when a presenter accidentally starts it twice.
        import socket
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 18446))
            except OSError:
                raise SystemExit(f"Port 18446 is already in use. Check {ORIGIN}/ before restarting.")
    if args.action != "serve":
        prepare(LAB, review=True)
        print("Starting private lab with cached images." if args.offline else "Building the private review stack…", flush=True)
        compose("up", "-d", *(["--no-build", "--pull", "never"] if args.offline else ["--build"]))
    wait()
    if args.action == "verify":
        verify()
    elif args.action == "bench":
        from benchmark import run
        run()
    elif args.action in ("demo", "serve"):
        if args.action == "demo":
            reset()
            enroll()
        serve(args.open)
    else:
        print(CONTROL + "/?caPort=28445")


if __name__ == "__main__":
    main()
