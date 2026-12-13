# Install, demonstrate and recover ZetaShield 2.4

## Choose the right deployment

| Component | Lab on this laptop | Four services locally | EC2 |
|---|---|---|---|
| mTLS gateway | 127.0.0.1:28443 | 127.0.0.1:8443 | Current public IPv4 on 8443 |
| Console | 127.0.0.1:28444 | 127.0.0.1:8444 | Host loopback 8444, use an SSH tunnel |
| Certificate authority | 127.0.0.1:28445 | 127.0.0.1:8445 | Host loopback 8445, use an SSH tunnel |
| Interactive controller | 127.0.0.1:18446 | Absent | Absent |
| Trust root | .review/certs | certs | Separate cloud root |
| Audit file | .review/logs/audit.log.jsonl | deploy/logs/audit.log.jsonl | Same relative path on the instance |

Use a trusted, single-user workstation. Local users who can reach the lab can control the demonstration. Do not forward or publish any lab port. Protect the Docker socket and host filesystem. A dashboard URL alone does not authenticate a workload.

### Requirements

Docker Desktop in Linux containers mode or Docker Engine with the Compose plugin, Python 3.10+, Git and OpenSSL 3. No pip packages or Make are needed for the demonstration. Use one lab per Docker daemon. Check `docker version`, `docker compose version` and `python --version` first. On Windows the bootstrap can use Git for Windows' OpenSSL binary. Internet is required to clone, fetch modules and download images on first build.

```powershell
git clone https://github.com/karthik5366/Zero-Trust-Micro-Proxy.git
cd Zero-Trust-Micro-Proxy
python scripts/review.py verify
python scripts/review.py demo --offline --open
```

The verifier changes the lab policy, exercises Learning, and restarts the gateway and CA. Close the interactive session before testing. The static project name is `zsreview`. Keep the terminal open during the lab. **Reset lab policy** restores the five base rules and clears the reader's emergency revocation. Re-enrollment alone changes no permission. The run history in the browser is transient. The audit file remains available across sessions.

- End the controller with Ctrl+C. Use `python scripts/review.py serve --open` to reconnect to an already-running lab without resetting policy.
- `python scripts/review.py down` removes lab containers and networks. It retains the named volumes, certificates, images and logs.
- `python scripts/review.py up` prepares the lab without launching the controller. `python scripts/review.py bench` builds it and measures short bursts. Run `python scripts/steady.py` against an idle, running lab in Enforce.
- Offline startup uses `--no-build --pull never`. Test it before leaving for the presentation. Rebuild after a source change.

### Four-service stack

From a clean checkout, run `python scripts/setup.py` followed by `docker compose up --build -d`. Then use `docker compose ps` and `docker compose logs --tail 30 gateway`. Check the dashboard on port 8444. To verify the ledger, run

```powershell
docker compose exec -T gateway /app/verifyaudit -file /app/logs/audit.log.jsonl
```

Run `docker compose down` to stop. Avoid `down -v` because it deletes persistent security state. The setup script preserves matching key pairs and refuses incomplete pairs. It generates the two secrets only when absent. Back up an existing system before migrating. Never copy test keys into an existing trust domain.

### Connect another HTTP container

1. Give the gateway and the HTTP application a dedicated internal Compose network. Keep host port publishing off for the application. The service must accept the forwarded path as written. Inspect [the lab overlay](../review/compose.yaml) and [sample NGINX content](../review/site/).
2. Add the route to the current policy in **Policies**. For example, `/docs/: http://docs:80` maps a prefix to the Compose service `docs`. Preserve the rest of the YAML. Review the destination as a trusted operator.
3. Use [enrollment](../control-plane/README.md) to obtain a workload identity. Start with no grant and check for 403. An approved GET rule can look like this in the existing `rules` list.

```yaml
- identity: spiffe://zetashield.local/ns/default/sa/summary-reader
  path_prefix: /docs/
  methods: [GET]
```

4. Save, check the policy revision, then repeat the same request with the same certificate. Check response content, a neighboring route and a second identity. Withdraw the grant and repeat the initial request. Prefix grants can cover descendants, so choose the narrowest appropriate prefix.
5. Record any changes outside the gateway, including bespoke backend authentication and firewall settings. A service reachable by a separate network path can bypass gateway policy.

### State and recovery

On first start, `deploy/policy.docker.yaml` seeds the gateway-state volume at `/app/state`. Thereafter `policy.yaml` and `revocations.json` in that volume carry access state. The CA uses ca-state at `/app/ca-state` for issuance metadata. Temporary join tokens expire on restart. Learning is transient and can let an otherwise denied request through. Restart always boots Enforce.

Back up the environment, CA, client credentials, gateway projection, seed, both volumes and log together while writers are stopped. Keep backups private and verify restored policy, revocations, issuer and log in isolation. Reverting a Git commit alone does not restore these files. An older version may not understand a newer audit record. Preserve divergent logs separately. Check the latest emergency revocations before exposing a restored server.

| Observation | Action |
|---|---|
| 18446 is busy | Reuse the existing browser session or close its controller with Ctrl+C. Do not reset a live demo from another terminal. |
| Cached image missing | Reconnect and run `python scripts/review.py verify`. Rehearse offline again. |
| Lab startup reports an unhealthy dependency | The lab waits for both Orders and Payments to accept local TCP connections before starting the gateway. Check `docker logs --tail 30 zsr3-orders` or `docker logs --tail 30 zsr3-payments` for the service named by Compose. Fix the startup error and rerun `python scripts/review.py verify`. |
| 401 on management action | Use the token from the matching environment privately. The lab controller needs no visible token. |
| TLS error | Check time, name or IP, trust root and matching client pair. A rejected handshake has no HTTP status. |
| 403 on a valid certificate | Check identity, method, path, emergency revocations and current revision. |
| Save returns 409 | Another writer changed the policy. Reload, compare changes and reapply only intended edits. |
| 503 from gateway | Inspect the selected service and route. The inventory route is intentionally unavailable in the test fixture. |
| Ledger behind or degraded | Compare the last verification time, written and verified counts, queue depth, drops and write errors. Pause traffic, preserve the original and check storage. Run the file verifier. Restore a known-good copy separately. Never silently cut a partial line or clear the file. |
| CA or gateway refuses startup | Inspect logs for incomplete state or mismatched keys. Restore the complete state or key pair instead of regenerating a CA. |

### Development checks

With Go 1.26 and the platform's race-detector compiler toolchain, run `go vet ./...` and `go test -race -count=1 ./...` separately inside `data-plane-proxy` and `control-plane/ca-server`. Run `python -m unittest discover -s scripts` and `node --test telemetry-dashboard/model.test.cjs` from the project root. The Compose lab provides integration coverage. Keep it separate from the public service.
