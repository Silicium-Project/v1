# Deployment

## Branches

| Branch | Environment | Site |
|---|---|---|
| `main` | production | https://siliciumlabs.org |
| `dev` | development, reachable through WireGuard (`infra/vpn/`) | https://dev.siliciumlabs.org |

A push to either branch runs `.github/workflows/release.yml`: governance qualification and tests,
Linux and Windows binaries, packages and installer, package repositories, site, then deploy. A failing
job stops the deployment.

## Releasing a component change

1. Push the component.
2. If `v1-network` changed, update its revision in `v1-chain` (every `Cargo.toml` and `Cargo.lock`),
   check each crate, and push `v1-chain`.
3. In `v1`, update `components.lock.json` and the submodule pointers, then push.

```bash
python3 tools/check-components-lock.py
```

## Server layout

| | Production | Development |
|---|---|---|
| binaries | `/opt/silicium` | `/opt/silicium-dev` |
| configuration | `/etc/silicium` | `/etc/silicium-dev` |
| data | `/var/lib/silicium` | `/var/lib/silicium-dev` |
| services | `silicium-node`, `silicium-api` | `silicium-node-dev`, `silicium-api-dev` |

Nothing is compiled on the server. `infra/vps/deploy.sh` (`SIL_ENV=prod|dev`) sends binaries and
units to a restricted helper that validates each name and writes atomically. It never touches the
ledger or node data.

## Secrets

`COMPONENTS_READ_TOKEN` gives CI read access to the private component repositories. Regenerating the
token invalidates the stored secret: set it again. Server secrets stay in `/etc/silicium*`.

## Before a production deployment

Make a [backup](backup.md). Required reviewers on the `production` environment and protection of
`main` must be checked in the repository settings; without them a push to `main` deploys without
approval.
