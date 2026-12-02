# Apply the dev hostname on an existing VPS

The repository uses `https://dev.siliciumlabs.org`, resolving to the private
WireGuard address `10.77.0.1`. Updating application artifacts does not update
`/etc/caddy/Caddyfile` or `/usr/local/sbin/silicium-deploy`: these require an
administrator. A successful older release can still have probed the legacy IP.

From a reviewed checkout containing this change, an administrator runs on the VPS:

```sh
sudo env SIL_DOMAIN=siliciumlabs.org bash infra/vpn/install-server.sh --caddy-only
```

This mode leaves WireGuard and the firewall untouched. It preserves the production
site and the old VPN endpoint for older clients, adds the dev domain restricted to
VPN/local clients, validates Caddy, and reloads the proxy. It restores the previous
Caddyfile if reloading or the HTTPS health check fails. It then installs the matching
restricted deployment helper; no sudoers or deployment account permissions change.

If `/etc/letsencrypt/live/dev.siliciumlabs.org/{fullchain,privkey}.pem` exists,
the script installs the certificate and its renewal copy/reload hook. Otherwise it
uses the existing Caddy internal CA. In that case clients must trust that CA; a DNS
name alone does not create a publicly trusted certificate. An administrator can
issue a certificate with the existing DNS-01 procedure in `install-server.sh` and
rerun this command. Do not put DNS API credentials in the repository.

Validate from a VPN client, without disabling TLS validation:

```sh
curl --fail https://dev.siliciumlabs.org/health
```

Then run `infra/vps/post-deploy-check.sh` with the exact release artifacts, and
Playwright against `E2E_BASE_URL=https://dev.siliciumlabs.org`. Check that the site,
package repositories and update manifests use this hostname. Use `E2E_DEPLOYED_VPN=1`; governance reads use the verified VPN source
without an operator bearer. Do not commit browser traces containing real node data. Tests and parsing checks cannot substitute for this deployed check.

Local checks:

```sh
python3 tools/check-components-lock.py
python3 -m unittest discover -s infra/vpn -p 'test_*.py' -v
python3 -m unittest discover -s infra/vps -p 'test_*.py' -v
bash -n infra/vpn/install-server.sh infra/vps/post-deploy-check.sh
```
