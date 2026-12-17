# Test policy

**Status: draft, to be validated by the team.** The first part describes what exists today; the second
part is a proposal.

## What runs today

| Repository | Checks in CI |
|---|---|
| `v1-network` | format, clippy, unit and integration tests (about 137 in `sil-node`, 4 `#[ignore]`), size rule (300 lines per file), `cargo deny` |
| `v1-chain` | `cargo check` and tests of the adapter, node, program, e2e and devnet-job |
| `v1-api` | `gofmt`, `go test -race ./...` |
| `v1-web` | `npm test`, `typecheck`, end-to-end tests on Chromium and WebKit |
| `v1` | `components` (pins match), `generated`, `meta`, `functional` and `multinode` (real nodes, cross-language) |

Tests marked `#[ignore]` depend on timing and run alone in CI.

## Proposed rules

1. A bug fix adds or keeps a test that fails without the fix.
2. An assertion is never weakened to make CI green without saying, in the test comment and the commit
   message, which property is given up and why (see `ci-regressions.md`, claims case).
3. An `#[ignore]` carries its reason and is run by a named CI job.
4. `dev` red on a push is fixed or reverted the same day.
5. A PR is merged only with green checks (enforced by the branch rule once the team can review each other).
