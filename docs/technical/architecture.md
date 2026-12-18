# Architecture

## Principle

A requester signs a job with their wallet and opens an escrow on Solana. Workers compute, verifiers
attest, and every decision is a deterministic rule over a signed ledger: there is no coordinator
committee ([ADR 0007](../adr/0007-no-committee.md)). The chain only pays, once, on the approvers'
signatures. Both sides share the same identifier, `job_id = SHA-256(job spec)`.

```mermaid
flowchart LR
  W[Website] -->|HTTPS| A[API]
  A -->|local control API| N[Node on the VPS]
  N <-->|libp2p| P[Other nodes]
  D[Desktop app] --> S[Daemon] --> L[Local node]
  L <-->|libp2p| P
  W -->|wallet signs deposit| C[(Solana escrow program)]
  P -->|settlements| C
```

## Repositories

| Repository | Content |
|---|---|
| `v1` | this meta-repository: documentation, pins, release workflow, deployment |
| `v1-network` | protocol, ledger, node, daemon, workloads (Rust) |
| `v1-chain` | Solana program, chain adapter, node binary with settlement |
| `v1-api` | accounts, job submission, network status (Go, SQLite) |
| `v1-web` | website (Vue), also embedded in the desktop app |
| `v1-desktop` | Tauri application |

See [ADR 0000](../adr/0000-independent-repositories.md). A component change reaches an environment
only when `components.lock.json` and the submodule pointer are updated here. `v1-chain` also pins a
`v1-network` revision, which must match.

## Network crates

| Layer | Crates |
|---|---|
| Types and encoding | `sil-types`, `sil-codec`, `sil-crypto`, `sil-config` |
| Transport and content | `sil-net`, `sil-transfer`, `sil-content`, `sil-models`, `sil-model` |
| Ledger | `sil-ledger`, `sil-ledger-store`, `sil-quota` |
| Node and control | `sil-node`, `sil-daemon`, `sil-control-api`, `sil-telemetry`, `sil-settlement` |
| Chain rules | `sil-chain-core`, `sil-attest`, `sil-reputation`, `sil-bayes` |
| Workloads | `sil-workload-api`, `sil-workload-spec`, `sil-wl-*`, `sil-batch`, `sil-sampling` |
| Engines and isolation | `sil-raytracer`, `sil-render-wasm`, `sil-pdf-block`, `sil-sandbox` |

## Life of a job

1. The website asks the API for the terms (fragments, rewards, quorum, leases).
2. The requester signs the job spec, deposits into the escrow, then signs the publication event.
3. The API forwards the event to its node, which gossips it.
4. A worker claims a fragment, computes it and submits the result hash.
5. Verifiers offer, are ranked, verify and attest.
6. Any node finalizes with a certificate of approvals.
7. A node submits the settlement; the program pays.

## Environments

`main` deploys production, `dev` deploys development. Both run on one VPS with separate services,
data, ports, node identities and network namespaces.

## Code rules

Rust files of `v1-network` are limited to 300 lines (checked in its CI). The other repositories do
not enforce this limit.
