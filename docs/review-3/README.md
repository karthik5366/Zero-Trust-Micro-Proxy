# Review 3 · ZetaShield 2.4

**Zero-Trust Micro-Segmentation Firewall Proxy**

Capstone Phase II · Group 39 · VIT Bhopal University

[Run the interactive lab](../../review/README.md) · [Full results](RESULTS.md) · [AWS recovery PDF](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/blob/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/EC2-restart-evidence.pdf) · [Source code](../../)

## Can a reporting worker read only what it needs?

The worker `summary-reader` has a valid certificate. It starts with no permissions. Grant three reads and the worker can fetch a guide from NGINX, the Prometheus build version and a catalog from Docker Registry. The neighboring Prometheus runtime endpoint stays blocked.

![The NGINX guide returns 403 before a grant, 200 after the grant, 403 after revocation, 200 after restoration and 403 after withdrawal](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/decision.png)

**Revoking an identity** blocks the worker while keeping its rules. Restoring the identity reactivates those rules. **Withdrawing a grant** removes the permission itself. The [recorded requests](access.json) include the decisions before and after a gateway and CA restart.

## How a request travels

![A workload connects to the Go gateway over mutual TLS. The gateway forwards an approved call over a private network. Certificate issuance and policy management sit outside the request path.](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/architecture.png)

The gateway uses one policy revision to authorize and route each request. The operator can trace a decision in the [console](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/console.png) and verify the saved audit chain. The lab connects three existing applications without changing their source code. The separate AWS installation runs the gateway, CA, Orders and Payments.

## Inspect the evidence

| Question | Result from 13 December 2026 | Supporting files |
|---|---|---|
| Did the right requests succeed? | Six verification groups passed, followed by 22 additional HTTP decisions. | [Access tests](RESULTS.md#a-new-reporting-worker) · [Lab screenshot](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/lab.png) |
| How did latency change with concurrency? | Local p95 latency was 1.747 ms at one client and 4.229 ms at eight clients during short bursts. | [Chart](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/performance.png) · [Method](RESULTS.md#performance) · [Burst data](benchmark.json) |
| Could it sustain the scheduled load? | All 3,600 reads succeeded in three minutes with zero skipped requests. | [Paced test](RESULTS.md#paced-check) · [Counters](steady.json) |
| What survived the EC2 address change? | The CA, client certificates, policy revision and prior audit history survived. The verifier accepted 3,881 records after startup. | [Initial check](cloud.txt) · [Recovery test](RESULTS.md#ec2-recovery-after-an-ip-change) · [17 checks](Evidence/EC2-restart.json) |

The performance measurements came from a local Docker lab. The cloud test measured recovery after one planned interruption. Its 15.6-second timing starts at Linux boot and ends at the on-host check. The laptop verified the public endpoint separately about five minutes later.

## Reproduce the local checks

From the repository root with [the prerequisites installed](../OPERATIONS.md#requirements), run each command after the previous one finishes.

```powershell
python scripts/review.py verify
python scripts/benchmark.py
python scripts/steady.py
python scripts/review.py down
```

The verifier changes the disposable lab policy and restarts services. Close the interactive lab first. For the public deployment, use the [EC2 guide](../../deploy/CLOUD_DEPLOY.md#verify-from-the-laptop) with the current address and separately provisioned credentials.

[Gateway](../../data-plane-proxy/) · [Certificate authority](../../control-plane/README.md) · [Operator console](../../telemetry-dashboard/README.md) · [Lab configuration](../../review/compose.yaml)
