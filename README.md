# Silicium v1

Silicium is a verifiable distributed computing network. Volunteer machines run tasks (computation,
embeddings, rendering), other machines verify the results, and payments settle on Solana. A result
is accepted only after verification, and no machine is paid for work it did not do.

![The Silicium website: live network status and the entry points to run a computation or a node](docs/assets/website.png)

Try it: [siliciumlabs.org](https://siliciumlabs.org) (Solana devnet, no real money). The
[quickstart](docs/user/quickstart.md) shows how to submit a computation or lend a computer.

## What Silicium does not do

- **No real money.** Everything runs on Solana devnet. Mainnet is not planned before the reputation
  model is finished and the whole has been reviewed from outside ([roadmap](docs/open-source/roadmap.md)).
- **No arbitrary code.** A node runs only the workloads of the catalogue
  ([workloads](docs/technical/workloads.md)): hashing, rendering, image resizing, PDF text, embeddings,
  classification and small model inference. You cannot upload your own program.
- **No privacy for job data.** Inputs and results travel between nodes and stay on them. Do not submit
  private or personal data ([privacy](docs/security/guarantees.md#6-privacy)).
- **No macOS.** The desktop application and the node are built for Windows and Linux.
- **No guaranteed delay.** A job waits until online machines claim and verify its fragments; with few
  machines online, it can take long or expire.

This repository is the **meta-repository**: architecture decisions, the release workflow, the
packaging and deployment scripts, and the pinned versions of every component. It is public. The
components are separate repositories, pinned here as git submodules.

## Components

| Path | Repository | Visibility | Content |
|---|---|---|---|
| `network/` | `v1-network` | private (public later) | P2P protocol, signed ledger, node, workloads (Rust workspace) |
| `apps/desktop/` | `v1-desktop` | private | Tauri desktop app: installs and supervises the node (Windows, Linux) |
| `apps/web/` | `v1-web` | private | Public website, network status, downloads, job pages (Vue, Vite) |
| `services/api/` | `v1-api` | private | Accounts, sessions, gateway to the node (Go, SQLite) |
| `chain/` | `v1-chain` | private | Solana program, chain adapter, devnet tooling (one Cargo workspace per crate) |
| `infra/` | this repository | public | Packaging script, VPS deploy and backup scripts, systemd units |
| `tools/` | this repository | public | Runtime fetch script (ONNX Runtime) |
| `docs/` | this repository | public | [Documentation](docs/README.md): users, security, operations, decisions |

`components.lock.json` lists the exact commit of each component. A component change reaches dev or
production only when its pin is updated in this repository.

## Clone

```bash
git clone --recurse-submodules https://github.com/Silicium-Project/v1.git
```

Private submodules need read access to the component repositories. Each component builds and tests
on its own: see [Build from source](docs/user/build-from-source.md) for the prerequisites and
commands, and [Environment variables](docs/user/environment-variables.md) for every setting.

## Branches and environments

- `main` is production. A push to `main` runs the release workflow in the `production` environment.
- `dev` is integration. A push to `dev` runs the same workflow in the `development` environment.
- Feature branches start from `dev` and come back by pull request.

| Environment | Site | Node and API |
|---|---|---|
| production | https://siliciumlabs.org | `/opt/silicium`; services `silicium-node`, `silicium-api` |
| development | https://dev.siliciumlabs.org, WireGuard VPN only (`infra/vpn/`) | `/opt/silicium-dev`; services `silicium-node-dev`, `silicium-api-dev` |

Both environments run on the same VPS, with separate paths, services, data directories, ports and
node identities. The development node does not bootstrap from production.

## Release workflow

`.github/workflows/release.yml` runs on each push to `dev` or `main`:

1. **tests**: format, clippy, `cargo test`, `go test`, `npm test`, and `cargo check` for each chain
   crate, on the pinned commits. Blocking: no later job runs if a suite fails.
2. **linux-binaries** and **windows-binaries**: node, raytracer, sandbox launcher, ONNX Runtime, API,
   WebAssembly render engine.
3. **linux-packages**: AppImage, `.deb` and `.rpm` (`infra/release/build-linux-desktop.sh`).
4. **windows-installer**: NSIS installer, signed with the code-signing certificate stored as an
   environment secret (`SIGN_PFX_B64`, `SIGN_PFX_PASSWORD`).
5. **site**: website build, with node bundles, installers and checksums in `downloads/`.
6. **deploy**: `infra/vps/deploy.sh` with `SIL_ENV=prod` (on `main`) or `SIL_ENV=dev` (on `dev`), then
   the site copied to the matching directory.

CI does not make backups. Run `infra/vps/backup.sh` from a workstation before approving a production
deployment. Backups are encrypted to a GPG public key; the private key is kept outside the workstation.

**Not yet enabled:** required reviewers on the `production` environment, and branch protection on
`main`. Until both are enabled, a push to `main` deploys to production without approval.

### Versions

The version appears in: `apps/desktop/package.json`, `apps/desktop/src-tauri/Cargo.toml`,
`apps/desktop/src-tauri/tauri.conf.json`, `apps/web/scripts/copy-app-installer.mjs` (`VERSION`), and
`infra/systemd/silicium-node.service` (`SIL_APP_VERSION`). Update all of them in one commit.

## Package repositories (DNF and APT)

The release workflow publishes signed DNF and APT repositories for each environment
(`infra/release/publish-repos.sh`): `silicium` in production under
`https://siliciumlabs.org/download/`, `silicium-dev` in development, behind the VPN. The metadata is
signed with the release key (`silicium-release.asc`), and `silicium.repo` sets `repo_gpgcheck=1`.
After publishing, the workflow checks that the production metadata answers.

On 2026-12-21 the production repositories serve version 1.1.24, the version of `main`.

## Language

All documentation is in English: READMEs, ADRs, design comments and commit messages. The node logs
and some code comments are in French. Technical documentation is in `docs/`.

## Linting

No linter configuration is committed. CI enforces `rustfmt`, `clippy -D warnings`, `gofmt`, `go vet`,
TypeScript type checking and the test suites. No Markdown linter is set up.

## Security

Report vulnerabilities to the maintainers in private. Do not open a public issue.
Never commit a key, a seed (`node.seed`), a token, a signing certificate or an `.env` file.

## Contact

Questions, partnerships, press and anything that is not a vulnerability: siliciumlab.project@gmail.com.
Vulnerabilities: see [SECURITY.md](SECURITY.md).

## License

MIT: see [LICENSE](LICENSE). The Rust workspace manifests declare the same license.
