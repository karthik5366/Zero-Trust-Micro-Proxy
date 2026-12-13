# EC2 deployment and changing public addresses

This guide covers the four-service configuration on an Ubuntu host. Run from the repository root as the deployment owner with Docker access. Only installation of the optional system unit requires sudo. The lab and its controller remain on the laptop.

## Before changing a live system

Check the instance identity and current public IPv4 in AWS. Verify the SSH host key through a trusted channel. Keep administrator and CA listeners on loopback. Restrict SSH and the demonstration gateway to the needed source addresses in the security group. Do not publish 8444, 8445, 9091 or 9092. Use a clean shell without exported `ZS_*` or `COMPOSE_*` overrides.

Preserve the current commit and images. Back up `.env`, the whole `certs` tree, policy seed, Docker configuration, running access state, CA state and audit log privately. In V2.3 export emergency revocations separately before stopping the gateway. Check the restored policy and blocks in isolation before directing traffic to a replacement. Use a host with Docker Compose, Python 3.10+, OpenSSL 3 and sufficient build space.

## Install or update

Clone the repository on the host. On an **empty installation only**, start with `bash deploy/vps_setup.sh --initialize`. This creates a private CA and secrets. On an **existing deployment**, get the validated release into the clean checkout, preserve the original credentials and run

```bash
bash deploy/vps_setup.sh
bash deploy/vps_setup.sh --check
```

On small instances, build one image at a time before the first command with `for svc in gateway ca-server orders payments; do docker compose build "$svc" || break; done`. The wrapper uses `deploy/ec2.py` and the EC2 metadata token service. If metadata is unavailable, add `--ip "$PUBLIC_IP"` with the verified current address. A mismatch with accessible instance metadata aborts the update.

On success, check the CA, Enforce mode, the matching server certificate, a signed Orders response, the CLI ledger result and `docker compose ps`. The cloud deployment exposes the gateway on port 8443. The gateway sees only the public CA, its leaf and its own private key. The host and CA are trusted. Never export the signing key or the server private key to the laptop.

## Refresh when EC2 starts

The included oneshot unit expects user `ubuntu`, Docker restart policies and `/home/ubuntu/Zero-Trust-Micro-Proxy`. Adjust its user and path before installing elsewhere. The unit requires IMDSv2 access on the host.

```bash
sudo install -m 0644 deploy/zetashield-refresh.service /etc/systemd/system/zetashield-refresh.service
sudo systemctl daemon-reload
sudo systemctl enable --now zetashield-refresh.service
systemctl show zetashield-refresh.service -p Result -p ExecMainStatus
bash deploy/vps_setup.sh --check
```

A completed oneshot may appear inactive. Confirm `Result=success` and `ExecMainStatus=0`. It updates the gateway IP SAN and cloud URL without replacing the CA, workload pairs or gateway key. It runs setup and readiness checks without invoking Docker. The gateway reloads its matching certificate. Existing workload credentials must still be valid. This is an IP refresh, not a client certificate scheduler.

If an address changes while the machine is already running, use `bash deploy/vps_setup.sh --refresh-only`. Check `journalctl -u zetashield-refresh.service -n 30` for a startup problem. An expired test fixture or client certificate also stops refresh. Restore or renew the affected pair explicitly, then repeat the check. Never solve an IP mismatch by disabling TLS verification.

## Verify from the laptop

Provision the cloud CA public certificate and the matching frontend, orders and payments test client pairs privately under `~/vps-certs`. For a new installation transfer just the named clients over verified SSH or enroll them with a separately verified CA. Never send keys through chat, Git, slides or a public bundle. Existing trusted clients continue to work after the address changes.

```powershell
$ip = Read-Host 'Current public IPv4 from AWS'
python scripts/cloud_check.py $ip
```

This makes three read-only HTTPS requests with certificate and IP checks. Expect 200, 403, 200. The elapsed times exclude the TLS handshake. If management access is needed, forward both loopback listeners in a separate terminal.

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18444:127.0.0.1:8444 -L 127.0.0.1:18445:127.0.0.1:8445 -i $key "ubuntu@$ip"
```

Set `$key` to your private SSH key path first. Open http://127.0.0.1:18444/?caPort=18445 and use the cloud administrator token privately. The CA URL in enrollment commands must use local port 18445. Close the tunnel with Ctrl+C after use. The public check needs no tunnel.

## Recovery

Keep the last known-good version until checks pass. If the update fails, limit ingress and preserve the failed state for investigation. Disable the refresh unit before returning to a version that lacks it. In a separate checkout restore the matched Compose file, original images and private backup, including the original policy and pre-upgrade audit file. Preserve later audit records as a separate file. V2.3 cannot verify the newer revisioned record format. Reconcile intervening revocations, confirm the current server SAN and test authorization before reopening ingress. If recovery cannot be verified, use the isolated lab and dated evidence for the presentation.
