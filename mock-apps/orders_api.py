#!/usr/bin/env python3
"""orders-api — protected backend service (V2.4 Hardened & Multi-Threaded)
Binds to 127.0.0.1:9091 by default, or configurable via BIND_HOST and PORT.
Uses ThreadingHTTPServer with request_queue_size=128 for high-concurrency tests.
Enforces Hop-2 HMAC signature verification when ZS_HMAC_SECRET is set."""
import hashlib
import hmac
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

QUIET_LOGS = os.environ.get("QUIET_LOGS", "") == "1"


class ThreadedHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    request_queue_size = 128
    daemon_threads = True

    def handle_error(self, request, client_address):
        _, exc, _ = sys.exc_info()
        if isinstance(exc, (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    # Send small status headers and JSON responses promptly on persistent connections.
    disable_nagle_algorithm = True
    protocol_version = "HTTP/1.1"

    def _verify_hmac(self):
        secret = os.environ.get("ZS_HMAC_SECRET", "")
        if not secret:
            return True  # Opt-in: allows direct baseline tests if secret is unset
        identity = self.headers.get("X-ZetaShield-Identity", "")
        signature = self.headers.get("X-ZetaShield-Signature", "")
        if not identity or not signature:
            return False
        payload = f"{self.command}|{self.path}|{identity}"
        expected = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, signature)

    def _send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._verify_hmac():
            self._send(401, {"error": "unauthorized: invalid or missing gateway signature"})
            return
        if self.path.startswith("/orders/"):
            self._send(200, {"service": "orders-api", "data": [{"id": 1, "item": "Laptop"}]})
        else:
            self._send(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        if QUIET_LOGS:
            return
        print(f"[orders-api] {fmt % args}")


if __name__ == "__main__":
    host = os.environ.get("BIND_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 9091))
    print(f"[orders-api] listening on {host}:{port} (threaded=True, HMAC enforced: {bool(os.environ.get('ZS_HMAC_SECRET'))})")
    ThreadedHTTPServer((host, port), Handler).serve_forever()
