# Deployment

## Branches

| Branch | Environment | Site |
|---|---|---|
| `main` | production | https://siliciumlabs.org |
| `dev` | development, reachable through WireGuard (`infra/vpn/`) | https://dev.siliciumlabs.org |

Feature branches start from `dev` and come back by pull request ([CONTRIBUTING.md](../../CONTRIBUTING.md)).
Both environments run on one VPS with separate paths, services, data, ports, node identities and network
namespaces; the development node does not bootstrap from production.

## Release workflow

`.github/workflows/release.yml` runs on each push to `dev` (environment `development`) or `main`
(environment `production`). A failing job stops the deployment.

1. **tests**: governance qualification, then format, clippy and tests of the network and the desktop app,
   `go test`, `npm test`, and `cargo check` and `cargo test` for each chain crate, on the pinned commits.
2. **linux-binaries** and **windows-binaries**: node, raytracer, sandbox launcher, ONNX Runtime, API,
   WebAssembly render engine.
3. **linux-packages**: AppImage, `.deb` and `.rpm` (`infra/release/build-linux-desktop.sh`).
4. **windows-installer**: NSIS installer, signed with the code-signing certificate stored as an
   environment secret (`SIGN_PFX_B64`, `SIGN_PFX_PASSWORD`).
5. **repositories**: signed update manifest, then the DNF and APT repositories
   (`infra/release/publish-repos.sh`): `silicium` in production under `https://siliciumlabs.org/download/`,
   `silicium-dev` in development, behind the VPN. Metadata is signed with the release key
   (`silicium-release.asc`); `silicium.repo` sets `repo_gpgcheck=1`. The workflow then checks that the
   production metadata answers.
6. **site**: website build, with node bundles, installers and checksums in `downloads/`.
7. **deploy**: `infra/vps/deploy.sh` with `SIL_ENV=prod` or `SIL_ENV=dev`, then the site.

On 2026-12-21 the production repositories serve 1.1.24, the version of `main`, and the development
repositories 1.1.27, the version of `dev`; both were installed and started in clean Ubuntu 24.04 and
Fedora 41 containers with the commands of the install page.

## Versions

The version appears in `apps/desktop/package.json`, `apps/desktop/src-tauri/Cargo.toml`,
`apps/desktop/src-tauri/tauri.conf.json` and `apps/web/scripts/copy-app-installer.mjs` (`VERSION`).
Update all of them in one commit. The deployment writes `SIL_APP_VERSION` in the unit of the node from
the packaged version.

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

Nothing is compiled on the server. `infra/vps/deploy.sh` (`SIL_ENV=prod|dev`) sends binaries to a
restricted helper that validates each name and writes atomically. It never touches the ledger or node
data.

The systemd units are not sent by the deployment. Root installs them once, with the helper, and the
helper writes them for each environment. After a change to `infra/systemd` or to the helper, run on the
server, from a checkout of the commit to deploy:

```bash
sudo bash infra/vps/install-deploy-helper.sh
```

Until this is done, the deployment stops before it copies anything.

## Secrets

`COMPONENTS_READ_TOKEN` gives CI read access to the private component repositories. Regenerating the
token invalidates the stored secret: set it again. Server secrets stay in `/etc/silicium*`.

## Before a production deployment

Make a [backup](backup.md): CI makes none. Two approvals are then needed, both enforced by
GitHub:

1. on the pull request to `main`, by a member other than the one who pushed last;
2. on each job of the `production` environment, by one of the integrators. The release waits until then.
