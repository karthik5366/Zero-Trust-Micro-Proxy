# Review 3 · Interactive access lab

[Review 3 guide](../docs/review-3/README.md) · [Recorded results](../docs/review-3/RESULTS.md) · [Setup and troubleshooting](../docs/OPERATIONS.md)

From the **repository root**, with [the prerequisites](../docs/OPERATIONS.md#requirements) installed, run

```powershell
python scripts/review.py demo --open
```

The controller opens the [local lab](http://127.0.0.1:18446/) and enrolls `summary-reader`. Keep the terminal open. The [page](lab.html) needs the running controller to send requests.

| Try this in the lab | What to look for |
|---|---|
| Send a verified GET for the NGINX guide. | **403**. The gateway recognizes the worker and finds no grant. |
| Click **Grant reads** and repeat the request. | **200**. The response includes the reporting guide. |
| Switch between Prometheus build information and runtime information. | **200** for the build version and **403** for runtime details. |
| Return to NGINX. Try **Revoke identity**, **Restore identity** and **Withdraw**, sending a GET after each change. | **403 → 200 → 403**. Restoring an identity keeps its existing grants. Withdrawing removes them. |
| Click **Verify ledger** and open the [console](http://127.0.0.1:28444/?lab=1&caPort=28445). | Match the worker, method, path and decision to the latest audit records. |

![Access lab with a verified request, the reporting worker controls and recent decisions](https://raw.githubusercontent.com/karthik5366/Zero-Trust-Micro-Proxy/6c3e9d0a058ac69dbbcb2368268e7332682207da/docs/review-3/lab.png)

The [Compose overlay](compose.yaml) adds NGINX, Prometheus and Docker Registry on private networks. The controller is local to the laptop. The [EC2 deployment](../deploy/CLOUD_DEPLOY.md) runs the separate four-service stack.

Press Ctrl+C in the terminal, then run `python scripts/review.py down`. The lab retains its volumes and credentials. After a successful first build, use `python scripts/review.py demo --offline --open` for an offline rehearsal.
