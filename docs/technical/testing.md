# Tests and continuous integration

| Component | Commands |
|---|---|
| `v1-network` | `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`, `cargo deny`, `python tools/check_size.py .` (300 lines per file) |
| `v1-chain` | `cargo check` in `adapter`, `devnet-job`, `e2e`, `node`, `program` |
| `v1-api` | `gofmt -l .`, `go vet ./...`, `go test -race ./...` |
| `v1-web` | type check, `npm test`, build, end-to-end tests on Chromium and WebKit |
| `v1` | `python3 tools/check-components-lock.py`, infrastructure tests under `infra/`, `functional` and `multinode` (real nodes, cross-language) |

Some node tests load the WebAssembly engines; build them first:

```bash
rustup target add wasm32-wasip1
cargo build -p sil-raytracer --bin sil-raytracer-block --target wasm32-wasip1 --release
cargo build -p sil-wl-render --bin sil-render-reference --target wasm32-wasip1
```

The CI pins the Rust toolchain (`RUSTUP_TOOLCHAIN` in the workflow); a newer local toolchain may
report other lints.

On Windows, two `v1-api` watchdog tests fail because UNIX datagram sockets are not available. CI runs
them on Linux.

`v1/.github/workflows/tests.yml` runs the component suites on the pinned commits before a release.

Tests that depend on timing are marked `#[ignore]` and run alone in CI.

## Rules (draft, to be validated by the team)

1. A bug fix adds or keeps a test that fails without the fix.
2. An assertion is never weakened to make CI green without saying, in the test comment and the commit
   message, which property is given up and why (see [CI regressions](ci-regressions.md), claims case).
3. An `#[ignore]` carries its reason and is run by a named CI job.
4. `dev` red on a push is fixed or reverted the same day.
5. A PR is merged only with green checks (enforced by a branch rule once the team can review each other).
