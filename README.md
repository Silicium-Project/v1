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
| `network/` | `v1-network` | private, [opens first](docs/open-source/scope.md) | P2P protocol, signed ledger, node, workloads (Rust workspace) |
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

## Where to go next

| You want to… | Read |
|---|---|
| Use Silicium (submit a job, lend a computer, run a node) | [User documentation](docs/README.md#for-users) |
| Understand how it works | [Architecture](docs/technical/architecture.md), [protocol](docs/technical/protocol/), [decisions (ADRs)](docs/adr/) |
| Contribute | [CONTRIBUTING.md](CONTRIBUTING.md), [scope of the opening](docs/open-source/scope.md), [tests and CI](docs/technical/testing.md) |
| Deploy or release | [Deployment and releases](docs/operations/deployment.md) |
| Know where the project goes | [Roadmap](docs/open-source/roadmap.md), [governance](docs/open-source/governance.md) |

Documentation is in English. The node logs and some code comments are in French.

## Security

Report vulnerabilities in private: see [SECURITY.md](SECURITY.md). Never commit a key, a seed
(`node.seed`), a token, a signing certificate or an `.env` file.

## Contact

Questions, partnerships, press and anything that is not a vulnerability: siliciumlab.project@gmail.com.

## License

MIT: see [LICENSE](LICENSE). The Rust workspace manifests declare the same license.
