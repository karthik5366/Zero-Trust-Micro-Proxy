# Credentials stay local

From the repository root, run `python scripts/setup.py` for the default stack. The isolated lab uses `.review/certs` automatically. Generated certificates, private keys, serials and local environment files stay outside Git and the Docker build context.

The CA mounts only `ca.pem` and `ca-key.pem`. The gateway mounts the projected `gateway/` directory read-only and sees only the public trust root, `proxy.pem` and `proxy-key.pem`. Bootstrapped service credentials belong to clients. The untrusted test fixture exists solely for local verification.

Keep backups of pairs together. Bootstrap refuses incomplete or mismatched material. Use [the enrollment and renewal guide](../control-plane/README.md) and [cloud deployment guide](../deploy/CLOUD_DEPLOY.md) for current workflows. The [archived generators](https://github.com/karthik5366/Zero-Trust-Micro-Proxy/blob/6c3e9d0a058ac69dbbcb2368268e7332682207da/Historics/README.md) can replace existing credentials. Keep them away from active certificate directories.
