# ZetaShield · Service access gateway

[![CI](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/actions/workflows/ci.yml) · **[Review 3 guide](docs/review-3/README.md)** · [Run the demo](#try-a-real-permission-change) · [Test results](docs/review-3/RESULTS.md) · [Setup](docs/OPERATIONS.md) · [AWS deployment](deploy/CLOUD_DEPLOY.md) · [MIT](LICENSE)

**A reporting service needs to read the Prometheus version. Should it also see runtime details?** ZetaShield lets an operator grant the first request and deny the second. The Go gateway authenticates each workload with mutual TLS, checks the HTTP method and path, and records the decision in a hash-linked audit log.

## Review 3

| Demonstration | Observed result |
|---|---|
| [Grant and withdraw access](docs/review-3/RESULTS.md#a-new-reporting-worker) | The gateway returned **403 → 200 → 403** for each of three unmodified applications. We tested NGINX, Prometheus and Docker Registry. |
| [Measure local performance](docs/review-3/RESULTS.md#performance) | The gateway served **3,600 of 3,600** scheduled reads over three minutes at 20 requests per second. |
| [Recover on AWS EC2](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/blob/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/EC2-restart-evidence.pdf) | A stop and start changed the public IP. The gateway refreshed its certificate automatically and the same three clients received **200, 403 and 200** again. |

![Live ZetaShield console showing service topology, system health and recorded decisions](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/console.png)

## Try a real permission change

The seven-container lab gives a reporting worker its own key and certificate. Each test sends a real HTTPS request through the gateway and checks the returned content.

Use Python 3.10+, Docker with Linux containers and Compose v2 or later, and OpenSSL 3. On Windows, Git for Windows also supplies OpenSSL. The first build needs internet access. Run from the repository root. Use `python3` on systems where Python 3 has that name.

```powershell
git clone https://github.com/karthik5366/Zero-Trust-Micro-Proxy.git
cd Zero-Trust-Micro-Proxy
python scripts/review.py demo --open
```

1. In the [access lab](http://127.0.0.1:18446/), keep `summary-reader` and **NGINX** selected. Click **Send verified GET**. Expect **403** even with a valid certificate.
2. Click **Grant reads**. Retry the same operation. Expect **200**. Try Prometheus build information and the Registry catalog.
3. Select Prometheus runtime information. Expect **403**. Change only the identity to `orders-service` and try the NGINX guide. Expect **403**.
4. Return to `summary-reader`. Click **Revoke identity** and retry the guide. Expect **403**. **Restore identity** reinstates the existing grant. **Withdraw** removes the grant itself.
5. Select **Verify ledger**. Open the [console](http://127.0.0.1:28444/?lab=1&caPort=28445) to inspect policies, identities, recent decisions and audit health.

Press Ctrl+C in the terminal, then run `python scripts/review.py down`. This stops the seven lab containers and retains local data. Each `demo` start resets the **lab** policy and enrolls a new reader. It leaves the four-service installation alone.

![The access lab after real requests to the gateway](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/lab.png)

## What sits in the request path?

![Client to Go gateway over mTLS, gateway to one private service over HTTP, with a separate certificate and management path](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/architecture.png)

The four-service deployment runs a gateway, certificate authority (CA), Orders and Payments. For each request, authorization and routing use the same policy snapshot. A failed policy write leaves the previous policy active. Restart restores the committed policy and emergency revocations, and always enters Enforce mode.

The lab adds NGINX, Prometheus and Registry on separate Docker networks. These applications run without source changes. Only the two bundled Python APIs check the gateway's additional HMAC over method, request target and identity. The second hop is private HTTP. Keep the backends off public and shared client networks.

The gateway batches audit events, flushes and syncs the file, then publishes those records to subscribers. A SHA-256 chain can detect inconsistent records in the file. It cannot independently prove completeness or defeat an administrator who can rewrite the entire file. The dashboard separates written and verified counts and reports dropped events and storage errors.

## Reproduce the evaluation

Run these serially with the interactive lab closed. The verification suite changes the disposable policy and restarts the two control services. It finishes in Enforce mode.

```powershell
python scripts/review.py verify
python scripts/benchmark.py
python scripts/steady.py
python scripts/review.py demo --offline --open
```

The first command exercises six groups, then checks 22 more HTTP decisions, stale edits, the gateway key mount and restart behavior. The next two commands measure short bursts and three minutes of paced local traffic. See [measurements, limitations and machine-readable results](docs/review-3/RESULTS.md). Offline mode requires a successful prior build and locally cached images.

The [EC2 recovery test](docs/review-3/RESULTS.md#ec2-recovery-after-an-ip-change) used the four-service deployment. Its [redacted record](docs/review-3/Evidence/EC2-restart.json) includes the startup check, client responses and audit continuity across the restart.

## Run only the four services

```powershell
python scripts/setup.py
docker compose up --build -d
docker compose ps
```

Open the [local console](http://127.0.0.1:8444/). The gateway on `8443` requires a client certificate. The CA and dashboard bind to loopback. The setup script creates private values in `.env` and credentials in `certs/`. Keep them private. The lab uses a separate `.review/` directory. Read [operations](docs/OPERATIONS.md) before upgrading an existing deployment.

| Area | Where to look |
|---|---|
| Request handling, access state, auditing | [Go gateway](data-plane-proxy/) |
| Issuance, proof of key ownership, renewal | [Micro-CA and enrollment](control-plane/README.md) |
| Dashboard and live event feed | [Console guide](telemetry-dashboard/README.md) |
| Private backend integration | [Compose](docker-compose.yml) and [lab services](review/compose.yaml) |
| Repeatable demonstrations | [Access lab](review/README.md), [operator guide](docs/OPERATIONS.md) and [scripts](scripts/) |
| Hosting and changing IP addresses | [EC2 deployment](deploy/CLOUD_DEPLOY.md) |

### Scope

ZetaShield 2.4 is a single-host capstone prototype for small HTTP services. The host, Docker administrators, CA and operator are trusted. The system does not provide full mesh encryption, multi-host consensus, hardware attestation or unattended client renewal. Learning mode can forward requests that Enforce would deny. Use it only in an isolated lab.

**Academic project** · Zero-Trust Micro-Segmentation Firewall Proxy · Group 39 · VIT Bhopal University

[Review 3 guide](docs/review-3/README.md) · [Version guide](docs/HISTORY.md) · [Earlier reports and figures](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/blob/6c3e9d0a058ac69dbbcb2368268e7332682207da/Historics/README.md)
