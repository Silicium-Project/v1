# Tests and continuous integration

| Component | Commands |
|---|---|
| `v1-network` | `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`, `python tools/check_size.py .` |
| `v1-chain` | `cargo check` in `adapter`, `devnet-job`, `e2e`, `node`, `program` |
| `v1-api` | `gofmt -l .`, `go vet ./...`, `go test -race ./...` |
| `v1-web` | type check, `npm test`, build |
| `v1` | `python3 tools/check-components-lock.py`, infrastructure tests under `infra/` |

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
