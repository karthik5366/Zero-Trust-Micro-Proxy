# Issue and renew a workload identity

The Go [Micro-CA](ca-server/) issues short-lived X.509 certificates for a service named by the operator. It binds the URI `spiffe://zetashield.local/ns/default/sa/<service>` to the public key in a verified certificate signing request. This is a project-specific identity scheme. It does not provide platform attestation or a SPIRE deployment.

1. Prepare the [local stack](../docs/OPERATIONS.md). In the console's certificate view, authenticate privately with the matching admin token. Create a single-use join token for `report-reader`. Keep the token private.
2. Run the enrollment command from the repository root. The hidden prompt keeps the token out of command history. Substitute the explicitly trusted root and matching local or forwarded CA address for your deployment.

```powershell
python control-plane/enroll.py --ca-url http://127.0.0.1:8445 --token - --name report-reader --trust-ca certs/ca.pem --out .review/clients/reader-v1
```

3. The CLI creates the private key on the client, checks the issuer, validates the certificate and key, then publishes the pair. Existing names are protected. A valid identity still needs a gateway rule.
4. Renew before expiry, while the old key and certificate are available. Use a fresh destination.

```powershell
python control-plane/enroll.py --ca-url http://127.0.0.1:8445 --renew --name report-reader --out .review/clients/reader-v1 --destination .review/clients/reader-v2
```

Test the replacement with your client before switching it over. Renewal requires proof of the existing private key, a new CSR and a valid, unrevoked identity. An earlier certificate is not automatically disabled by renewing. Emergency revocation applies to the workload identity. Issuance metadata and renewal replay identifiers persist in the CA volume. Pending join tokens are held in memory and must be reissued after a restart.

For the seven-service lab, use port 28445 and `.review/certs/ca.pem`. For EC2, use the [SSH tunnel](../deploy/CLOUD_DEPLOY.md) and the independently trusted cloud root. Never expose the HTTP CA publicly. The default token window and leaf validity are different. Check the actual issued expiry. Plan renewal explicitly.
