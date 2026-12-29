# Tests and continuous integration

| Component | Commands |
|---|---|
| `v1-network` | `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`, `cargo deny`, `python tools/check_size.py .` (300 lines per file) |
| `v1-chain` | `cargo check` and `cargo test` in `adapter`, `devnet-job`, `e2e`, `node`, `program` (the program tests run on the host, without a validator) |
| `v1-api` | `gofmt -l .`, `go vet ./...`, `go test -race ./...` |
| `v1-desktop` | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`, each with `--manifest-path src-tauri/Cargo.toml` |
| `v1-web` | type check, `npm test`, build, end-to-end tests on Chromium and WebKit |
| `v1` | `python3 tools/check-components-lock.py`, infrastructure tests under `infra/`, `functional` and `multinode` (real nodes, cross-language), secret scan of new commits and, weekly, of the whole history (`secrets.yml`, TruffleHog) |

Some node tests load the WebAssembly engines; build them first:

```bash
rustup target add wasm32-wasip1
cargo build -p sil-raytracer --bin sil-raytracer-block --target wasm32-wasip1 --release
cargo build -p sil-wl-render --bin sil-render-reference --target wasm32-wasip1
```

The CI pins the Rust toolchain (`RUSTUP_TOOLCHAIN` in the workflow); a newer local toolchain may
report other lints.

`.github/workflows/dependencies.yml` looks for known vulnerabilities in the dependencies of every component:
`cargo deny`, `staticcheck`, `govulncheck` and `npm audit`, when a component changes and every day. GitHub runs
scheduled workflows from the default branch only: the daily run starts once the file is on `main`.

On Windows, two `v1-api` watchdog tests fail because UNIX datagram sockets are not available. CI runs
them on Linux.

`.github/workflows/tests.yml` in `v1` runs the component suites on the pinned commits, on every pull request that
touches more than documentation and before a release: job `components` (network, API, site, chain) and job `desktop`
(Rust shell of the desktop app, on Linux). The Windows-only code of the desktop app is compiled by the release
workflow, but its tests do not run there.

Tests that depend on timing are marked `#[ignore]` and run alone in CI.

## Coverage and critical path

Coverage is measured by the `coverage` workflow (weekly and on demand; it is too slow for every pull
request) with `cargo llvm-cov` (Rust), `go test -coverprofile` (API) and `vitest --coverage` (site).
`tools/coverage/report.py` reads the reports, ignores test files, and prints the share of lines of the
whole component and of its **critical path** against `tools/coverage/policy.json`.

The critical path is the code where a bug costs money or breaks a guarantee of the protocol:

| Component | Critical path |
|---|---|
| `v1-network` | the ledger and its storage, settlement, the on-chain rules and the reputation (`sil-ledger`, `sil-ledger-store`, `sil-settlement`, `sil-chain-core`, `sil-reputation`, `sil-bayes`), cryptography and encoding (`sil-crypto`, `sil-codec`, `sil-attest`), the peer network and the node (`sil-net`, `sil-node`) |
| `v1-chain` | the whole escrow program (`program/src`) |
| `v1-api` | the HTTP server, jobs, authentication, wallet, devices, pricing policy, node client and the store |
| `v1-web` | signing, the calls to the chain and to the API, the workloads |

Two numbers per component: a **target** (80 % of the critical path, 60 % overall) that we aim at, and
a **floor** just under the measured value, below which the workflow fails. A floor is raised when the
coverage rises and never lowered without a line in the pull request that says why. Coverage counts
lines run, not behaviours checked: a test that fails when the code is broken matters more than the
percentage (the program tests were each checked by breaking the program on purpose).

A test must not slow the pull request check down: host-side tests, no network, no real clock. The
whole escrow program suite runs in under a second.

## Rules (draft, to be validated by the team)

1. A bug fix adds or keeps a test that fails without the fix.
2. An assertion is never weakened to make CI green without saying, in the test comment and the commit
   message, which property is given up and why (see [CI regressions](ci-regressions.md), claims case).
3. An `#[ignore]` carries its reason and is run by a named CI job.
4. `dev` red on a push is fixed or reverted the same day.
5. A PR is merged only with green checks and the approval of another member. On `v1`, GitHub enforces the approval
   and the `meta` check; the other checks are read by the reviewer.
