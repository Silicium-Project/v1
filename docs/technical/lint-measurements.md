# Warnings: initial and final measurement

Measured on 2026-12-21 on the Rust code of the network (`v1-network`), with the toolchain CI uses (1.99.1).
The rules adopted and the reason for each exception are in `docs/contributing/lint-policy.md` of `v1-network`.

## The two states

| State | Commit | Date | Rust lines | Crates |
|---|---|---|---|---|
| Initial | `803c4eb`, first commit of the V1 code (`crates/` of the monorepo, kept in the private history of the team) | 2026-11-06 | 20 706 | 25 |
| Final | `dev` of `v1-network` (`12db9e2`) with the lint policy branch | 2026-12-21 | 59 399 | 38 |

The V1 code has no history before 2026-11-06: the earlier prototype (`Workbench`) is another code base.
The initial measurement is therefore the first commit of V1, not October.

## Results

| Measure | Initial | Final |
|---|---|---|
| `cargo clippy` with the rules CI enforces (`-D warnings`) | 0 | 0 |
| `cargo clippy -W clippy::pedantic` (not enforced) | 345 | 1 173 |
| … per 1 000 lines of Rust | 16.7 | 19.7 |
| `#[allow]` attributes | 3 | 34 on `dev`; each with a reason on the lint policy branch |

**Reading.** The rules CI enforces have stayed at zero warnings from the first commit: `-D warnings` makes any
new warning fail the build. The stricter `pedantic` group is not enforced; its density rose from 16.7 to 19.7
per 1 000 lines while the code grew almost three times.

Most frequent `pedantic` warnings in the final state:

| Lint | Count | What it asks |
|---|---|---|
| `must_use_candidate` | 363 | mark functions whose result should not be ignored |
| `missing_errors_doc` | 202 | document when a function returns an error |
| `cast_possible_truncation` | 152 | review number conversions that may lose bits |
| `unreadable_literal` | 51 | separators in long numbers |
| `doc_markdown` | 48 | code names in backticks in comments |

`cast_possible_truncation` (152) is the one that can hide a bug, in code that counts money and units; it is the
first candidate to enforce. The others are style or documentation.

## Reproduce

```bash
# final, from v1-network
cargo clippy --workspace --all-targets -- -D warnings
cargo clippy --workspace --all-targets --message-format=json -- -W clippy::pedantic
# initial, from a checkout of 803c4eb (monorepo, no pinned toolchain)
RUSTUP_TOOLCHAIN=1.99.1 cargo clippy --workspace --all-targets --message-format=json -- -W clippy::pedantic
```

Warnings are counted once per lint and source position (a warning repeated by a test build is counted once).
