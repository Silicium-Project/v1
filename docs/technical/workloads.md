# Workloads

Each workload is described once, in [contracts/workloads](../../contracts/workloads/README.md);
`node tools/workloads/generate.mjs` generates the Rust, Go and TypeScript files.

| Id | Checked by | Maximum input | Open to new jobs |
|---|---|---|---|
| `calcul/sha256` | recompute | 8 MiB | yes |
| `rendu/raytracer` | sampling | 8 MiB | yes |
| `batch/resize` | sampling | 32 MiB | yes |
| `batch/pdf-text` | sampling | 32 MiB | yes |
| `batch/embed` | sampling with tolerance | 8 MiB | yes |
| `batch/classify` | sampling with tolerance | 32 MiB | yes |
| `ia/chat` | recompute | 4 KiB | yes |
| `ia/agents` | recompute | 32 KiB | no |
| `embedding/e5-small` | sampling with tolerance | 8 MiB | no |
| `image/batch` | sampling | 8 MiB | no |

The unit of payment is one input byte, or one pixel for rendering. A job is split into fragments,
each claimed, verified and paid separately.

## Adding one

Write the descriptor, generate, implement the `Workload` trait in `v1-network` (split, execute,
verify, combine, limits, policy), register it, and add the escrow terms in `sil-chain-core`.
Determinism matters: a verifier must reach the same result, or the workload must declare a tolerance.
