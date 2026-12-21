# Build from source

Most people should install the desktop application or the packages ([quickstart](quickstart.md)). This page
is for people who want to build, test or change a component.

**Access.** The components are private repositories today ([scope](../open-source/scope.md)). Without read
access to them, only this repository (documentation, infrastructure scripts, workload descriptors) can be
cloned. `v1-chain` and `v1-desktop` also fetch `v1-network` as a git dependency, so they need access to it.

## Prerequisites

The versions are the ones CI uses (`.github/workflows/tests.yml`). Older versions may work; they are not tested.

| Tool | Version | Needed for |
|---|---|---|
| git | any recent | everything (`--recurse-submodules`) |
| Rust | 1.99.1, with `rustfmt`, `clippy` and the target `wasm32-wasip1` | `network`, `chain`, `apps/desktop` |
| Go | 1.26 (`services/api/go.mod`) | `services/api` |
| Node.js | 24, with npm | `apps/web`, `apps/desktop`, workload generation |
| Python | 3.10 or later | `tools/`, `infra/` scripts and their tests |
| Linux libraries for the desktop app | `libwebkit2gtk-4.1-dev libgtk-3-dev libsoup-3.0-dev libayatana-appindicator3-dev librsvg2-dev patchelf` (Debian, Ubuntu) | `apps/desktop` on Linux |

`v1-network` pins its toolchain in `rust-toolchain.toml`: `rustup` installs 1.99.1 and the WebAssembly target
on the first `cargo` command in that folder.

Windows works for every component. Two `v1-api` watchdog tests need UNIX datagram sockets and fail on
Windows; CI runs them on Linux.

## Get the code

```bash
git clone --recurse-submodules https://github.com/Silicium-Project/v1.git
cd v1
```

Each submodule is checked out at the commit pinned in `components.lock.json`, which is what development or
production runs.

## Build and test each component

Run the commands from the component folder. They are the same as CI ([tests and CI](../technical/testing.md)).

| Component | Folder | Build | Check before a pull request |
|---|---|---|---|
| Network and node (`sil-node`) | `network/` | `cargo build --release` | `python3 tools/check_size.py .`, `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace` |
| Node with Solana settlement (`silicium-node`) | `chain/node/` | `cargo build --release` | same `fmt`, `clippy`, `test` with `--manifest-path <crate>/Cargo.toml`, for each of `adapter`, `devnet-job`, `e2e`, `node`, `program` |
| API | `services/api/` | `go build ./cmd/silicium-api` | `gofmt -l .` (must print nothing), `go vet ./...`, `go test -race ./...` |
| Website | `apps/web/` | `npm ci`, then `npm run build` | `npm run typecheck`, `npm test` |
| Desktop app | `apps/desktop/` | `npm ci`, `npm run sidecars`, then `npm run build` (`build:dev` for the dev channel) | `cargo fmt`, `cargo clippy`, `cargo test` with `--manifest-path src-tauri/Cargo.toml` |

Some node tests load the WebAssembly render engines. Build them once:

```bash
cd network
cargo build -p sil-raytracer --bin sil-raytracer-block --target wasm32-wasip1 --release
cargo build -p sil-wl-render --bin sil-render-reference --target wasm32-wasip1
```

The embedding workload needs ONNX Runtime next to the node binary. It is not committed;
`tools/runtime/fetch_onnxruntime.py` downloads the pinned version and checks its hash:

```bash
python3 tools/runtime/fetch_onnxruntime.py linux dist/linux-amd64
```

## Run what you built

1. Start a node: [Run a node](run-a-node.md), with a configuration from [Node configuration](configuration.md).
   Without a `[chain]` section, the node settles nothing; `[testnet] free_work = true` lets it compute
   unpaid work on a test network.
2. Start the API against that node: set at least `SIL_API_NODE_URL` and `SIL_API_NODE_TOKEN_FILE`
   ([environment variables](environment-variables.md#api-services-api)), then run
   `go run ./cmd/silicium-api` in `services/api/`.
3. Start the website: `npm run dev` in `apps/web/`. Without `VITE_API_BASE`, it calls the API on the same
   origin; the Vite development server forwards `/v1` to it.

Every setting is listed in [environment variables](environment-variables.md).

## Something did not work?

Open an issue with the command, the output and your system, or write to siliciumlab.project@gmail.com.
A step that fails on a clean machine is a bug of this page.
