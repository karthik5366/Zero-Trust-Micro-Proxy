"""Three-minute, fixed-rate check for the isolated local lab. No external targets."""
import datetime as dt
import http.client
import json
import math
import ssl
import time

from review import LAB, api, require

RATE = 20
SECONDS = 180
TARGET = "/orders/list?limit=1"


def main():
    context = ssl.create_default_context(cafile=str(LAB / "certs/ca.pem"))
    context.load_cert_chain(LAB / "certs/frontend-service.pem", LAB / "certs/frontend-service-key.pem")
    conn = http.client.HTTPSConnection("127.0.0.1", 28443, context=context, timeout=4)

    def read():
        conn.request("GET", TARGET)
        res = conn.getresponse()
        body = res.read()
        return res.status == 200 and json.loads(body) == {"service": "orders-api", "data": [{"id": 1, "item": "Laptop"}]}

    require(api("status")["mode"] == "enforce", "This measurement requires Enforce.")
    report = dict(utc=dt.datetime.now(dt.timezone.utc).isoformat(), duration_s=SECONDS, per_second=RATE,
                  path=TARGET, protocol="One persistent HTTP/1.1 connection over verified mTLS", windows=[])
    try:
        for _ in range(3):
            require(read(), "Warm-up failed.")
        time.sleep(.25)
        first = api("status")
        start = time.perf_counter()
        for minute in range(SECONDS // 60):
            elapsed = []
            failed = skipped = 0
            for i in range(60 * RATE):
                due = start + minute * 60 + i / RATE
                delay = due - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
                t = time.perf_counter()
                if t - due >= 1 / RATE:
                    skipped += 1
                    continue
                try:
                    if read():
                        elapsed.append((time.perf_counter() - t) * 1000)
                    else:
                        failed += 1
                except (OSError, http.client.HTTPException, ValueError):
                    conn.close()
                    failed += 1
            elapsed.sort()
            row = dict(minute=minute + 1, good=len(elapsed), failed=failed, skipped=skipped)
            for p in (50, 95, 99):
                row[f"p{p}_ms"] = round(elapsed[math.ceil(len(elapsed)*p/100)-1], 3) if elapsed else None
            report["windows"].append(row)
            print(row, flush=True)
        time.sleep(max(0, start + SECONDS - time.perf_counter()))
    finally:
        conn.close()
    for _ in range(40):
        time.sleep(.1)
        if api("status")["metrics"]["queue_depth"] == 0:
            break
    api("audit/verify", {})
    final = api("status")
    report["counts"] = {k: final["metrics"][k]-first["metrics"][k]
                        for k in ("dropped", "write_errors", "allow", "deny", "error")}
    report["verified"] = final["ledger"]["intact"]
    report["policy_unchanged"] = (first["policy_revision"] == final["policy_revision"]
                                  and final["mode"] == "enforce")
    print(report["counts"], flush=True)
    (LAB / "steady.json").write_text(json.dumps(report, indent=2) + "\n")
    require(report["policy_unchanged"] and report["verified"] and
            all(row["failed"] == 0 for row in report["windows"]) and
            report["counts"]["dropped"] == report["counts"]["write_errors"] == 0,
            "Check .review/steady.json for errors. Always report skipped slots separately.")


if __name__ == "__main__":
    main()
