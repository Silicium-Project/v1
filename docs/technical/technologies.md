# Technologies

What each component is built with, and why. Versions are those of the `dev` branches on 2026-12-21;
lock files (`Cargo.lock`, `go.sum`, `package-lock.json`) hold the exact ones.

## Languages and toolchains

| Component | Language | Toolchain | Why |
|---|---|---|---|
| `v1-network`, `v1-chain` | Rust, edition 2024 | 1.99.1 (`rust-toolchain.toml`) | One static binary per platform, no garbage-collector pauses in the node, memory safety on input parsed from untrusted peers, and the same rule crates (`sil-chain-core`) compiled into the node and the Solana program |
| `v1-api` | Go | 1.26 | A small HTTP service with the standard library; one dependency (SQLite) |
| `v1-web` | TypeScript, Vue 3 | Node.js 24, Vite 6 | The same build serves the website and the desktop window |
| `v1-desktop` | Rust and the `v1-web` build | Tauri 2 | A native shell that reuses the website and shares Rust code with the node, with a much smaller installer than a bundled browser |

## Main libraries

| Role | Library | Version | Where |
|---|---|---|---|
| Peer-to-peer transport, discovery, gossip, relay, NAT traversal | `libp2p` (TCP, QUIC, Noise, Yamux, Gossipsub, Kademlia, AutoNAT, relay, UPnP) | 0.57 | `sil-net` |
| Hole punching | `sil-dcutr`, a copy of `libp2p-dcutr` 0.15.0 with a retry fix | — | [technical debt](tech-debt.md) |
| Async runtime | `tokio` | 1 | node, daemon |
| Local control API | `axum` | 0.8 | `sil-control-api` |
| Signatures, hashes, encoding | `ed25519-dalek` 2, `sha2` 0.10, `ciborium` 0.2 (CBOR) | | `sil-crypto`, `sil-codec` |
| WebAssembly sandbox for file parsing and rendering | `wasmtime`, `wasmtime-wasi` | 50 | `sil-render-wasm`, `sil-wl-pdf` ([ADR 0011](../adr/0011-wasm-file-parsing-on-windows.md)) |
| PDF | `lopdf` | 0.47 | `sil-wl-pdf` |
| Images | `image` (PNG, JPEG) | 0.25 | batch workloads |
| Model inference (embeddings, chat, agents) | `ort` (ONNX Runtime binding, `load-dynamic`) with ONNX Runtime 1.31.1, `tokenizers` | `=2.0.0-rc.2`, 0.21 | `sil-wl-embed`, `sil-wl-agents` |
| Solana program and client | `solana-program` 3, `solana-sdk` 3, `solana-client` 3.1 | | `v1-chain` |
| Database | `modernc.org/sqlite` (pure Go, no C compiler) | 1.62 | `v1-api` |
| Website | `vue` 3.5, `vue-router` 4.5, `@solana/web3.js` 1.99 | | `v1-web` |
| In-browser checks and previews | `onnxruntime-web` 1.31.1, `@huggingface/tokenizers`, `pdfjs-dist` | | `v1-web` |
| Desktop | `tauri` 2, `tauri-plugin-deep-link`, `tauri-plugin-single-instance` | | `v1-desktop` |
| Tests | `cargo test`, `go test`, Vitest 2, Playwright 1.65 | | [Tests and CI](testing.md) |

## Infrastructure

| Need | Choice | Why |
|---|---|---|
| Payment and escrow | Solana, **devnet** only | Each fragment is paid by its own transaction, and the approvals, Ed25519 like the node keys, are checked on chain by the Ed25519 precompile ([settlement](protocol/settlement.md)). No real money until the rules are proven |
| Hosting | One VPS, systemd units, no containers in production | Two environments side by side with separate paths and services ([deployment](../operations/deployment.md)) |
| Development network access | WireGuard (`infra/vpn/`) | The dev site and repositories are not public |
| Packages | DNF and APT repositories signed with OpenPGP, NSIS installer signed with Authenticode, AppImage | The install paths of the target systems |
| Local multi-node tests | Podman or Docker ([`infra/podman`](../../infra/podman/README.md)) | Several nodes on one machine |
| CI | GitHub Actions | One workflow per component, the release workflow here |

## Not used, on purpose

- No central server for tasks: every decision is a rule over the signed ledger
  ([ADR 0007](../adr/0007-no-committee.md)).
- No user-supplied code: workloads are a fixed list ([workloads](workloads.md)).
- No GPU execution provider: inference runs on the CPU, the same path on every machine.
