# ZetaShield 2.4 test results

[Review 3 guide](README.md) · [Access decisions](#a-new-reporting-worker) · [Performance](#performance) · [EC2 recovery](#ec2-recovery-after-an-ip-change) · [Reproduce](#repeat-it)

13 December 2026 · The lab and initial EC2 checks used service build `59abd27`. The lab tools and CI were extended at `3625646`. The [EC2 recovery test](#ec2-recovery-after-an-ip-change) used release `v2.4.0` at `d0def6c`. Each audit count describes the cumulative history at the time of that check.

## A new reporting worker

The lab controller sent verified HTTPS requests to a Go gateway. It validated successful responses using the guide text, the Prometheus version or the registry's empty catalog.

| Existing application | GET target | Before grant | With grant | After withdrawal |
|---|---|---:|---:|---:|
| NGINX | `/docs/` | 403 | 200 | 403 |
| Prometheus 3.5.0 | `/api/v1/status/buildinfo` | 403 | 200 | 403 |
| Docker Registry v2 | `/v2/_catalog?n=1` | 403 | 200 | 403 |

The independent Orders identity remained denied for all three reads. The same reporting worker could not access Prometheus runtime information. That makes **13 checked outcomes**. Three more cover signed query strings and cross-service access. Six cover policy promotion, enforcement, identity revocation and recovery. See the [22 decisions in execution order](access.json).

![A single reader's initial rejection, grant, emergency block, restoration and permission withdrawal](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/decision.png)

The initial six test groups covered TLS and policy, network boundaries and backend signatures, CA enrollment and single-use tokens, administrative control, temporary Learning and audit verification. All six passed in both the lab and a separately bootstrapped four-service checkout on this laptop. The additional checks ran in the lab only.

- A stale policy save returned 409. The approved revision, Enforce and an emergency block survived a gateway and CA restart.
- The gateway certificate directory contained only three files. The CA signing key was absent.
- The offline run finished with **10,432** local records verified, including previous traffic. The screenshot was taken earlier. Its counter is a different point in the same history.
- The browser exercise used real grant, revoke, restore and verify controls. A classroom usability study is still pending.

## Performance

Windows laptop, Ryzen 5 5600H, Docker Desktop, local loopback. The Python client used HTTP/1.1 over verified mutual TLS to the Go gateway and the signed Orders backend. It checked the JSON response to `GET /orders/list?limit=1`. Each worker reused one connection after three warm-ups. Elapsed request time includes reading and validating the response. Successful latency samples use nearest-rank percentiles.

![Requests per second and 95th percentile latency by concurrent client count](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/performance.png)

| Clients | Good / sent | Seconds | Good requests/s | p50 ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 250 / 250 | 0.3561 | 702.0 | 1.385 | 1.747 | 1.977 |
| 4 | 1,000 / 1,000 | 0.4880 | 2,049.0 | 1.849 | 2.684 | 3.020 |
| 8 | 2,000 / 2,000 | 0.7351 | 2,720.8 | 2.795 | 4.229 | 4.938 |

The [burst data](benchmark.json) describe a single short sample per concurrency level. All bursts lasted under a second. Throughput rose alongside tail latency. These results cannot establish maximum capacity, cold connection cost or a cloud latency guarantee.

### Paced check

One persistent connection scheduled 20 reads per second for 180 seconds. A request that missed a full slot would count as skipped. All 3,600 scheduled reads succeeded, with zero skips, failed reads, audit drops or write errors. The gateway recorded 3,600 additional allows. The policy revision stayed unchanged and the ledger verified. [Raw windows and counters](steady.json)

| Minute | Good / scheduled | p50 ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|
| 1 | 1,200 / 1,200 | 2.438 | 3.002 | 3.499 |
| 2 | 1,200 / 1,200 | 2.404 | 2.879 | 3.059 |
| 3 | 1,200 / 1,200 | 2.389 | 2.990 | 4.090 |

## Initial EC2 deployment check

Four containers ran in Enforce with five base rules. A Windows client validated the cloud CA, current IPv4 and server certificate. Each public request negotiated TLS 1.3 using its own client credential. The client checked the service identity in successful responses.

| Certificate | GET | HTTP | Time after handshake |
|---|---|---:|---:|
| frontend-service | `/orders/list?limit=1` | 200 | 32.0 ms |
| orders-service | `/payments/balance` | 403 | 22.7 ms |
| payments-service | `/payments/balance?currency=INR` | 200 | 36.5 ms |

The CLI verified **3,864** records, including V2.3 history. The address refresh service passed its initial check and was enabled for future boots. [Initial check transcript](cloud.txt)

## EC2 recovery after an IP change

We stopped and started the same EC2 instance running [v2.4.0](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/releases/tag/v2.4.0). AWS assigned a different public IPv4 address. All four containers started automatically. The [startup service](../../deploy/CLOUD_DEPLOY.md#refresh-when-ec2-starts) read the new address from EC2 metadata using IMDSv2 and refreshed the gateway certificate without operator intervention. The CA, gateway public key and three client certificates stayed the same.

The **on-host check passed 15.6 seconds after Linux boot**. About five minutes later, the [public check](../../scripts/cloud_check.py) on the laptop verified the server certificate against the trusted CA and the new IP address. The laptop repeated the three requests over TLS 1.3 with mutual authentication. We also matched the certificate fingerprint from the public endpoint to the replacement on disk.

| Client identity | GET target | Before shutdown | After startup |
|---|---|---:|---:|
| `frontend-service` | `/orders/list?limit=1` | 200 | 200 |
| `orders-service` | `/payments/balance` | 403 | 403 |
| `payments-service` | `/payments/balance?currency=INR` | 200 | 200 |

The 403 was expected. Orders still lacked permission to read the balance. The gateway stayed in Enforce mode with five rules at revision `3d89216e6222`. The emergency block list was empty in both cloud checks. The local lab tested persistence of an active block.

The verifier accepted **3,871 records before shutdown and 3,881 after startup**. Record 3,871 retained its hash and record 3,872 linked to it. The ten additions were one certificate reload, one startup read, three public HTTP decisions and five interrupted TLS handshakes. The handshakes ended before HTTP and their cause remains uncertain. The gateway reported zero audit drops or write errors.

All **17 checks passed** in this single recovery trial. We did not measure total downtime or the earliest time a public client could reconnect. Earlier V2.3 wide-area trials saw intermittent timeouts.

[One-page recovery summary (PDF)](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/blob/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/EC2-restart-evidence.pdf) · [Redacted checks, certificate fingerprints, audit links and client results (JSON)](Evidence/EC2-restart.json)

## Repeat it

Use the [setup guide](../OPERATIONS.md). In a clean lab run `python scripts/review.py verify`, then `python scripts/benchmark.py` and `python scripts/steady.py`. Raw outputs go under `.review/`. Keep results tied to hardware, revision, workload and date. Do not compare these bursts directly with old native loopback, unverified HTTP or wide-area tests. Use the separate [cloud check](../../deploy/CLOUD_DEPLOY.md) for the public address.
