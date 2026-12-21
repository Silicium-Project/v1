# Technical debt

What we know is not done right, why it was left, and what it costs. Started on 2026-12-21 from the code on
`dev`, the [roadmap](../open-source/roadmap.md), the [CI regressions](ci-regressions.md) and the
[logs](logging.md) pages.

**Rules.** A line is added when a shortcut is taken on purpose or found, in the same pull request. A line is
removed by the pull request that fixes it, with its link in the commit message. "Cost" says what happens if
the line stays: it is how we choose what to fix first.

## Process and repository

| Debt | Why it was left | Cost if it stays | Where |
|---|---|---|---|
| No branch protection on `main` and `dev`: CI does not block a merge, and the review by another member is not enforced | The team is too small to review every pull request quickly; a rule nobody can satisfy would block all work | Three pull requests of `v1-network` were merged with red CI; a broken change can reach production | `docs/eip-tech5/ruleset-main-dev.json` (prepared), [CI regressions](ci-regressions.md) |
| A push to `main` deploys to production without approval (no required reviewers on the `production` environment) | Same reason | A mistaken push is deployed at once | `README.md`, release workflow |
| `SIL_STRICT_PINS` is off: pins may point to commits that are not on a component's `main` | Components did not all work on one `main` branch yet | Production can run code that was never merged | `CONTRIBUTING.md`, `tools/check-pins.py` |
| Coverage is measured weekly, not on every pull request | The coverage build is too slow for each pull request | A drop in coverage is seen up to a week late | [Tests and CI](testing.md) |
| Commit messages are in French in practice, the rule says English | Habit of the team | Outside contributors cannot read the history; the rule is not credible | `CONTRIBUTING.md` |
| No Markdown linter | Not set up | Broken links in the documentation are found by readers | `README.md` |

## Protocol and chain

| Debt | Why it was left | Cost if it stays | Where |
|---|---|---|---|
| The verifier draw seed is the `Submit` id, chosen by the claimant, not a slot hash nobody chooses alone | The rest of ADR 0010 came first | A claimant can try ids until the draw suits them; acceptable on devnet only | ADR 0010 |
| No migration of the ledger format between versions | Decided (ADR 0014) but not built | A format change forces every node to restart from an empty ledger | ADR 0014 |
| The test of claims was relaxed: two nodes may compute the same fragment | The stricter property failed under the 2 s propagation delay | Wasted computation; the second result is discarded, nothing is paid twice | [CI regressions](ci-regressions.md) |
| 12 tests are `#[ignore]` in `v1-network` (timing, real collector, model files) | They depend on time, network or large files | They run only in dedicated jobs or by hand; a regression there is seen late | `v1-network` |

## Node and dependencies

| Debt | Why it was left | Cost if it stays | Where |
|---|---|---|---|
| `sil-dcutr` is a copy of `libp2p-dcutr` 0.15.0 with our retry fix | The fix was needed before an upstream release | Upstream fixes must be copied by hand; the copy drifts | `v1-network/sil-dcutr` |
| The ONNX binding `ort` is a pre-release (`2.0.0-rc.2`, C API version 17) and the runtime shipped is 1.31.1; every node logs `ort 2.0 may have compatibility issues` at start | ort only compares minor versions: it stops on an older runtime and warns on a newer one, then asks the runtime for API 17, which 1.31.1 provides. The reference test (`sil-wl-embed/tests/reference.rs`, vectors measured in Python with 1.31.1) passed on 2026-12-21 on Windows | The reference test is `#[ignore]` and runs only by hand, and the preflight checks only that a result is not empty: a runtime or model update that changes the vectors would not be caught before verifiers disagree. Fix: move to a stable `ort` matching the runtime, and run the reference test in CI | `Cargo.toml`, `tools/runtime/fetch_onnxruntime.py` |
| `node.log` in the desktop app is never rotated | Not needed so far | The file grows without limit on a machine that runs for months | `sil-daemon` |
| No request id shared between the API and the node | Not designed | An API error is matched to the node log by time only | [Logs](logging.md) |
| The node logs in French, the API in English | History of the code | Harder for outside readers; mixed searches | [Logs](logging.md) |
| Two API watchdog tests fail on Windows | UNIX datagram sockets do not exist there | Windows developers see red tests | [Tests and CI](testing.md) |

## Product

| Debt | Why it was left | Cost if it stays | Where |
|---|---|---|---|
| Workloads other than rendering and PDF text were not checked for safe parsing of untrusted files | Rendering and PDF came first (ADR 0011) | A crafted input could crash or slow a node | ADR 0011 |
| `batch` has no shared test vectors | Not done yet | Website, API and node could disagree on the format without a test failing | ADR 0017 |
| Probes between peers are not run on a multi-node network | Wired with unit tests only | Reputation metrics from probes are unproven | ADR 0013, M1 |
