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

Follow [Add a type of computation](../open-source/add-a-workload.md): descriptor, generated files, `Workload`
trait in `v1-network`, registration, run on a local network. A workload that uses an existing unit needs no
new rule in `sil-chain-core`, but the Solana program must be redeployed before it can pay for it.
Determinism matters: a verifier must reach the same result, or the workload must declare a tolerance.
