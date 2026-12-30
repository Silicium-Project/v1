# Regressions caught by CI

What the continuous integration found, what was done about it, and what it does **not** show.
Every line comes from the run history of the repositories (`gh run list`, `gh run view`); run ids
are given so each case can be checked.

## Cases in `v1-network`

| Date (2026) | Change | What failed | Run | How it ended |
|---|---|---|---|---|
| 11-30 | PR #2, DCUtR retries | `cargo deny`: wildcard dependency of `sil-net` on `sil-dcutr` | 46519788686 | merged on 12-02 with the `rust` check still red on its last commit |
| 12-07 | PR #7, drop an advisory exception | `cargo deny`: RUSTSEC-2026-0649 on `serde_json 1.0.154` | 47934580141 | green after `dev` was merged into the branch (23:30) |
| 12-09 | PR #8, one computation per fragment | size rule: `claim_policy.rs` had 304 lines (max 300) | 48375203503 | split 10 minutes later (`e979ddd`) |
| 12-09 | PR #8 | test `each_fragment_is_computed_once_by_idle_workers`: 6 computations, 5 expected | 48377357590 | merged with `rust` red |
| 12-09 | PR #9, run that test alone | same test, same result | 48384422128 | merged with `rust` red |
| 12-02 | PR #4, network protocol | three red runs, the last fix before green was splitting three files above 300 lines | – | green at 21:03, then merged |
| 12-01 → 12-02 | PR #3, task propagation | 7 red runs (6 size rule, 1 dependency policy) | – | **still open**, not merged |

### The claims regression in detail

The test asserts that three idle workers compute each of the 5 fragments of a job once. After
PR #8 it failed in `v1-network` and in `v1` (job `components` and `multinode`, at least 8 runs between
12-09 and 12-12 on `dev`, on the pin branch and on `docs/adr-0013-reputation-rewrite`).

It was fixed on 12-13 by `4524416`, which **relaxed the assertion**: it no longer asserts the number of
computations (two nodes can compute the same fragment before seeing the other's claim, and the
second result is discarded). It now asserts that each fragment has one accepted attempt and is computed
at least once. The first, stricter property ("never computed twice") is therefore not guaranteed any
more; the test comment says so. The test stays `#[ignore]` and runs alone in CI because it depends on the
2 s claim propagation step.

## A case in `v1-api`: closed workloads that stayed open

On 2026-11-17 the batch operators were added to `v1-api` from the shared descriptors. The website already
refused new jobs for `image/batch` and `embedding/e5-small`, which `batch/*` replaces; the API did not.

| Time (UTC) | Commit | Run | Result |
|---|---|---|---|
| 14:48 | `e852d0c` descriptors `batch/resize` and `batch/embed` | 44107116245 | `TestWorkloadIDsListTheOpenDescriptors` fails: the open list contains `embedding/e5-small` and `image/batch` |
| 15:17 | `5d4a924` descriptor `batch/pdf-text` | 44112709100 | same test, same failure |
| 15:30 | `1d5f2b3` fix(policy) | 44115075714 | green |

The fix changed the code, not only the test: `internal/policy/policy.go` now lists both workloads in
`closedWorkloads`, so the API refuses new jobs for them, like the website. Without the test, the API would
have accepted paid jobs for workloads the website had closed. The test list was extended in the same commit
with the new operators.

Runs where a test failed and only the test changed afterwards (for example `ia/chat` on 2026-11-20 in
`v1-api`, runs 44765217052 and 44765680348) are not counted as regressions caught.

## Failed runs in the other repositories

| Repository | Failed runs | Period (2026) | Failing steps |
|---|---|---|---|
| `v1-api` | 9 | 11-15 → 11-20 | `gofmt` (4), `go test -race` (5) |
| `v1-web` | 6 | 11-15 → 11-25 | `npm test` (4), `typecheck`, `test:e2e` |
| `v1-chain` | 5 | 11-15 → 11-20 | `cargo check` of `e2e` and `devnet-job` |

## What this does not show

- **No merge was blocked by CI in this period.** `main` and `dev` had no branch protection, and PRs #2, #8 and
  #9 were merged with a red `rust` check. CI detected the failures; nothing forced a fix before merging.
  Since 2026-12-22, `v1` requires a pull request, an approval and the `meta` check. The private components
  have no such rule: GitHub offers it for free on public repositories only.
- Of the 20 failed runs in the three repositories above, this file does not say which were fixed by a
  code change and which by a rerun. Only the `v1-network` cases were read in detail.
- The `functional` job of `v1` also failed once on a Docker Hub rate limit (`toomanyrequests`); a rerun
  passed. That is an infrastructure failure, not a regression.
