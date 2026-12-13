# Operator console

The Go gateway serves this static UI on its management listener. Open [the lab](http://127.0.0.1:28444/?lab=1&caPort=28445) or the [default installation](http://127.0.0.1:8444/). Use a private SSH forward to manage EC2. The operator token is required for privileged actions. It stays in page memory. Close the tab when finished.

- **Overview** combines the current policy, route configuration and recent decisions. A configured route does not prove a service is up.
- **Workloads** includes policy identities, discovered callers and revocations. An emergency block takes precedence over a grant. Releasing that block leaves the underlying rule unchanged.
- **Policies** displays active grants, the policy revision and observed requests. Editing uses a base revision. Reload on conflict. Learning can allow unmapped traffic. Keep live systems in Enforce.
- **Audit** separates records synced to storage from the most recently verified prefix. The feed uses server-sent events and bounded history. Use Verify file or the independent CLI to check the whole file.
- **Certificates** supports join tokens and the issuance registry. A workload created outside the CA's API may be absent. Supply the address that the enrollment client can actually reach. For example, use `?caPort=18445` for a CA tunneled on that local port.

Store no secrets in URLs or screenshots. Keep the management listener local. The UI runs from local assets and needs no CDN. Run `node --test telemetry-dashboard/model.test.cjs` from the root to check the dashboard's decision model.
