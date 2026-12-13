# What the December 13 test showed

ZetaShield 2.4 · 13 December 2026 · service build `59abd27`. The lab tools and CI were extended at `3625646`. Results describe the recorded sessions. Subsequent traffic changes the live counters.

## A new reporting worker

The lab controller sent verified HTTPS requests to a Go gateway. It validated successful responses using the guide text, the Prometheus version or the registry's empty catalog.

| Existing application | GET target | Before grant | With grant | After withdrawal |
|---|---|---:|---:|---:|
| NGINX | `/docs/` | 403 | 200 | 403 |
| Prometheus 3.5.0 | `/api/v1/status/buildinfo` | 403 | 200 | 403 |
| Docker Registry v2 | `/v2/_catalog?n=1` | 403 | 200 | 403 |

The independent Orders identity remained denied for all three reads. The same reporting worker could not access Prometheus runtime information. That makes **13 checked outcomes**. Three more cover signed query strings and cross-service access. Six cover policy promotion, enforcement, identity revocation and recovery. See the [22 decisions in execution order](access.json).

![A single reader's initial rejection, grant, emergency block, restoration and permission withdrawal](decision.png)

The initial six test groups covered TLS and policy, network boundaries and backend signatures, CA enrollment and single-use tokens, administrative control, temporary Learning and audit verification. All six passed in both the lab and a separately bootstrapped four-service checkout on this laptop. The additional checks ran in the lab only.

- A stale policy save returned 409. The approved revision, Enforce and an emergency block survived a gateway and CA restart.
- The gateway certificate directory contained only three files. The CA signing key was absent.
- The offline run finished with **10,432** local records verified, including previous traffic. The screenshot was taken earlier. Its counter is a different point in the same history.
- The browser exercise used real grant, revoke, restore and verify controls. A classroom usability study is still pending.

## Performance

Windows laptop, Ryzen 5 5600H, Docker Desktop, local loopback. The Python client used HTTP/1.1 over verified mutual TLS to the Go gateway and the signed Orders backend. It checked the JSON response to `GET /orders/list?limit=1`. Each worker reused one connection after three warm-ups. Elapsed request time includes reading and validating the response. Successful latency samples use nearest-rank percentiles.

![Requests per second and 95th percentile latency by concurrent client count](performance.png)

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

## Separate EC2 deployment

Four containers ran in Enforce with five base rules. A Windows client validated the cloud CA, current IPv4 and server certificate. Each public request negotiated TLS 1.3 using its own client credential. The client checked the service identity in successful responses.

| Certificate | GET | HTTP | Time after handshake |
|---|---|---:|---:|
| frontend-service | `/orders/list?limit=1` | 200 | 32.0 ms |
| orders-service | `/payments/balance` | 403 | 22.7 ms |
| payments-service | `/payments/balance?currency=INR` | 200 | 36.5 ms |

The CLI verified **3,864** cumulative records, including V2.3 history. The current-address refresh service ran successfully using IMDSv2 and was enabled for boot. This test did not include a subsequent EC2 stop and start. Three requests show reachable, authenticated behavior at a point in time. They provide no availability guarantee. Earlier V2.3 WAN trials saw intermittent timeouts. [Redacted transcript](cloud.txt)

## Repeat it

Use the [setup guide](../OPERATIONS.md). In a clean lab run `python scripts/review.py verify`, then `python scripts/benchmark.py` and `python scripts/steady.py`. Raw outputs go under `.review/`. Keep results tied to hardware, revision, workload and date. Do not compare these bursts directly with old native loopback, unverified HTTP or wide-area tests. Use the separate [cloud check](../../deploy/CLOUD_DEPLOY.md) for the public address.
