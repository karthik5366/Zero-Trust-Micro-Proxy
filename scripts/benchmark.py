"""Bounded loopback benchmark for the isolated review gateway."""
import concurrent.futures
import datetime as dt
import http.client
import json
import math
from pathlib import Path
import ssl
import threading
import time

LAB = Path(__file__).resolve().parents[1] / ".review"
EXPECTED = {"service": "orders-api", "data": [{"id": 1, "item": "Laptop"}]}


def phase(clients, per_client=250):
    ctx = ssl.create_default_context(cafile=str(LAB / "certs/ca.pem"))
    ctx.load_cert_chain(LAB / "certs/frontend-service.pem", LAB / "certs/frontend-service-key.pem")
    start = []
    gate = threading.Barrier(clients, action=lambda: start.append(time.perf_counter()), timeout=30)

    def work(worker):
        h = http.client.HTTPSConnection("127.0.0.1", 28443, context=ctx, timeout=5)
        def get():
            h.request("GET", "/orders/list?limit=1")
            r = h.getresponse()
            body = r.read()
            return r.status == 200 and json.loads(body) == EXPECTED

        times = []
        try:
            for _ in range(3):
                if not get():
                    raise RuntimeError("Warm-up failed. Check identity and lab status.")
            gate.wait()
            for _ in range(per_client):
                t = time.perf_counter()
                try:
                    if get():
                        times.append((time.perf_counter() - t) * 1000)
                except (OSError, http.client.HTTPException, ValueError):
                    h.close()
            return times, time.perf_counter()
        finally:
            h.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=clients) as pool:
        results = list(pool.map(work, range(clients)))
    seconds = max(end for _, end in results) - start[0]
    samples = sorted(v for batch, _ in results for v in batch)
    pct = {f"p{p}_ms": round(samples[math.ceil(len(samples)*p/100)-1], 3) if samples else None for p in (50,95,99)}
    return dict(clients=clients, attempted=clients*per_client, good=len(samples), elapsed_s=round(seconds, 4),
                good_rps=round(len(samples)/seconds, 1), **pct)


def run():
    report = {"at": dt.datetime.now(dt.timezone.utc).isoformat(), "path": "/orders/list?limit=1",
              "protocol": "HTTP/1.1 over verified mTLS, persistent connections, three warm-ups per client",
              "runs": []}
    for n in (1, 4, 8):
        row = phase(n)
        report["runs"].append(row)
        print(json.dumps(row), flush=True)
        (LAB / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n")
        if row["good"] != row["attempted"]:
            raise SystemExit("Incomplete run. Results retain failures.")
        time.sleep(1)


if __name__ == "__main__":
    run()
