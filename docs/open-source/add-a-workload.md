# Add a type of computation

A type of computation is called a *workload*. This guide adds a small one from start to end: `text/count-lines`,
which counts the lines of a file. You need two repositories, `v1` and `v1-network`, and no access to our servers.

Every block of code below was applied as written, and the job ran on a local network.

## Before you start

Open an issue first and describe the workload. It is accepted only if it follows these rules:

- **The requester sends data, never code.** The program that computes is part of the node.
- **Another node can check the result.** Either it finds exactly the same bytes, or the difference allowed is
  measured and written in the descriptor.
- **The work can be cut** into fragments that are computed separately.
- **The time, memory and output have a limit.**

Two nodes must agree, so avoid what changes from one machine to another: the clock, random numbers without a
fixed seed, the order of a `HashMap`, the number of threads, and floating-point results compared byte for byte.

## 1. Prepare the two repositories

Install the tools of the [local development space](https://github.com/Silicium-Project/v1-network/blob/dev/docs/contributing/local-dev.md),
and Node.js 24 for the generator. Fork both repositories, then clone them side by side:

```bash
git clone https://github.com/<you>/v1.git
git clone https://github.com/<you>/v1-network.git
```

Work from the `dev` branch of each. Run `python tools/local_network.py --check` in `v1-network` once: if it
fails now, the problem is not your workload.

## 2. Describe the workload

In `v1`, create `contracts/workloads/text-count-lines.json`:

```json
{
  "schema": "silicium.workload/v1",
  "id": "text/count-lines",
  "description": "Counts the line feeds of a file. One unit = one input byte. Each fragment is a range of bytes; a verifier counts it again.",
  "unit": "bytes_input",
  "label_key": "submit.workloadCountLines",
  "input": { "params": [], "max_input_bytes": 8388608 },
  "split": { "max_fragments": 16, "target_size": 262144 },
  "terms": { "reward_per_unit": 100, "verifier_reward_per_unit": 10 },
  "verification": { "policy": "recompute" },
  "limits": { "wall_ms": 120000, "memory_bytes": 67108864, "output_bytes": 8 },
  "deposit": "supported",
  "resources": { "compute": 20, "memory": 10, "network": 20, "storage": 20 },
  "ui": { "input": "file", "result": "text" }
}
```

Every field is explained in [contracts/workloads](../../contracts/workloads/README.md). Two choices matter most.

**The unit** decides what is paid. `bytes_input` pays each fragment for its share of the input bytes. Keep it: a
new unit changes the rules of the Solana program.

**The verification policy** decides how others check the result:

| Policy | A verifier | Choose it when |
|---|---|---|
| `recompute` | does the whole fragment again and compares | the computation is cheap and gives the same bytes everywhere |
| `sampling` | does some blocks again, drawn after the result is published | the computation is expensive and gives the same bytes everywhere |
| `sampling_tolerance` | does some blocks again and compares vectors by cosine | a pinned model gives slightly different numbers on each machine |

Then generate the Rust description of the workload, from `v1`:

```bash
SIL_NETWORK_DIR=../v1-network node tools/workloads/generate.mjs
```

With PowerShell, run `$env:SIL_NETWORK_DIR = "../v1-network"` first, then the command without its first word. The
generator says that it skips the API and the website: that is normal, they are private.

## 3. Write the computation

Everything from here is in `v1-network`. A workload is one crate that knows nothing about the network, the
ledger or the payment. Create `sil-wl-lines/Cargo.toml`:

```toml
[package]
name = "sil-wl-lines"
description = "Workload text/count-lines: counts line feeds by ranges of bytes, checked by full recomputation."
version.workspace = true
edition.workspace = true
license.workspace = true

[dependencies]
sil-codec.workspace = true
sil-crypto.workspace = true
sil-workload-api.workspace = true
sil-workload-spec.workspace = true

[lints]
workspace = true
```

`sil-wl-lines/src/lib.rs`:

```rust
//! Workload `text/count-lines`: each fragment is a range of input bytes whose line feeds are counted.
//! Policy `Recompute`: a verifier counts the range again. A result is a `u64`, little-endian.

#![cfg_attr(
    test,
    allow(clippy::unwrap_used, reason = "tests fail loudly on purpose")
)]

use sil_codec::{decode, encode};
use sil_crypto::sha256;
use sil_workload_api::{
    Evidence, FragmentSpec, InputReader, Limits, Output, Verdict, VerificationPolicy, Workload,
    WorkloadError, limits_of, policy_of,
};
use sil_workload_spec::TEXT_COUNT_LINES;

/// The input is read by pieces: the memory used does not depend on its size.
const READ_STEP: u64 = 1024 * 1024;

#[derive(Debug, Clone, Copy, Default)]
pub struct LinesWorkload;

/// Range of bytes of a fragment. The parameters come from the network: check them before use.
fn range_of(spec: &FragmentSpec, input_len: u64) -> Result<(u64, u64), WorkloadError> {
    let (start, end): (u64, u64) =
        decode(&spec.params, 64).map_err(|e| WorkloadError::BadSpec(e.to_string()))?;
    if start > end || end > input_len {
        return Err(WorkloadError::BadSpec("range outside the input".into()));
    }
    Ok((start, end))
}

fn count(input: &dyn InputReader, spec: &FragmentSpec) -> Result<u64, WorkloadError> {
    let (mut position, end) = range_of(spec, input.len())?;
    let mut lines = 0;
    while position < end {
        let step = (end - position).min(READ_STEP);
        let bytes = input.read(position, step as usize)?;
        lines += bytes.iter().filter(|byte| **byte == b'\n').count() as u64;
        position += step;
    }
    Ok(lines)
}

impl Workload for LinesWorkload {
    fn id(&self) -> &'static str {
        TEXT_COUNT_LINES.id
    }

    fn limits(&self) -> Limits {
        limits_of(&TEXT_COUNT_LINES)
    }

    fn policy(&self) -> VerificationPolicy {
        policy_of(&TEXT_COUNT_LINES)
    }

    /// Same cut as the payment rule of `bytes_input` (`sil-chain-core/src/units.rs`).
    fn split(
        &self,
        input: &dyn InputReader,
        fragments: u32,
    ) -> Result<Vec<FragmentSpec>, WorkloadError> {
        if fragments == 0 || fragments > TEXT_COUNT_LINES.max_fragments {
            return Err(WorkloadError::BadInput("number of fragments".into()));
        }
        let len = input.len();
        let count = u64::from(fragments).min(len.max(1));
        let (base, extra) = (len / count, len % count);
        let mut start = 0;
        (0..count)
            .map(|index| {
                let end = start + base + u64::from(index < extra);
                let params =
                    encode(&(start, end)).map_err(|e| WorkloadError::BadSpec(e.to_string()))?;
                start = end;
                Ok(FragmentSpec {
                    index: index as u32,
                    params,
                })
            })
            .collect()
    }

    fn execute(
        &self,
        input: &dyn InputReader,
        spec: &FragmentSpec,
    ) -> Result<Output, WorkloadError> {
        Ok(Output {
            result: count(input, spec)?.to_le_bytes().to_vec(),
            milestones: Vec::new(),
        })
    }

    /// Blocks a verifier can draw. One: with `Recompute`, the whole fragment is done again.
    fn block_count(&self, _spec: &FragmentSpec) -> Result<u32, WorkloadError> {
        Ok(1)
    }

    fn verify(
        &self,
        input: &dyn InputReader,
        spec: &FragmentSpec,
        output: &Output,
        _sample: &[u32],
    ) -> Result<Verdict, WorkloadError> {
        let expected = count(input, spec)?.to_le_bytes();
        if output.result == expected {
            return Ok(Verdict::Approve);
        }
        Ok(Verdict::Reject(Evidence::new(
            0,
            output.result_hash(),
            sha256(&expected),
            "different line count",
        )))
    }

    /// Result of the job, from the results of its fragments in order.
    fn combine(&self, outputs: &[Output]) -> Result<Vec<u8>, WorkloadError> {
        let mut total = 0u64;
        for output in outputs {
            let bytes = <[u8; 8]>::try_from(output.result.as_slice())
                .map_err(|_| WorkloadError::BadInput("fragment result".into()))?;
            total = total.saturating_add(u64::from_le_bytes(bytes));
        }
        Ok(total.to_le_bytes().to_vec())
    }
}

#[cfg(test)]
mod tests;
```

Keep these three points in your own workload:

- `split` must give exactly the number of fragments asked, as long as the input is big enough. Otherwise the job
  waits for a fragment that does not exist, or the payment does not match the work.
- `verify` returns `Reject` when the result is wrong, and an error when it could not check. Never the reverse: a
  rejection costs the other node its reputation.
- The input, the parameters and the result come from strangers. Check sizes before you allocate, and never
  `unwrap`.

`sil-wl-lines/src/tests.rs`:

```rust
use crate::LinesWorkload;
use sil_workload_api::{FragmentSpec, MemoryInput, Output, Verdict, Workload};

const TEXT: &[u8] = b"one\ntwo\nthree\nfour";

#[test]
fn the_fragments_add_up_to_the_whole_file() {
    let input = MemoryInput(TEXT);
    for fragments in 1..=16 {
        let specs = LinesWorkload.split(&input, fragments).unwrap();
        assert_eq!(specs.len(), fragments as usize);
        let outputs: Vec<Output> = specs
            .iter()
            .map(|spec| LinesWorkload.execute(&input, spec).unwrap())
            .collect();
        let total = LinesWorkload.combine(&outputs).unwrap();
        assert_eq!(total, 3u64.to_le_bytes(), "{fragments} fragments");
    }
}

#[test]
fn a_wrong_result_is_rejected() {
    let input = MemoryInput(TEXT);
    let spec = &LinesWorkload.split(&input, 1).unwrap()[0];
    let honest = LinesWorkload.execute(&input, spec).unwrap();
    let verdict = LinesWorkload.verify(&input, spec, &honest, &[]).unwrap();
    assert_eq!(verdict, Verdict::Approve);
    for result in [4u64.to_le_bytes().to_vec(), Vec::new(), vec![0; 9]] {
        let forged = Output {
            result,
            milestones: Vec::new(),
        };
        let verdict = LinesWorkload.verify(&input, spec, &forged, &[]).unwrap();
        assert!(matches!(verdict, Verdict::Reject(_)));
    }
}

#[test]
fn parameters_from_a_stranger_are_checked() {
    let input = MemoryInput(TEXT);
    let long = MemoryInput(&[b'\n'; 100]);
    let outside = LinesWorkload.split(&long, 1).unwrap().remove(0);
    let garbled = FragmentSpec {
        index: 0,
        params: vec![1, 2, 3],
    };
    for spec in [outside, garbled] {
        assert!(LinesWorkload.execute(&input, &spec).is_err());
    }
}
```

## 4. Connect it to the node

Five small additions. Check the lines of `node_registry.rs` and `preflight.rs` twice: without them everything
still compiles and the tests pass, but no node offers the workload.

| File | Add |
|---|---|
| `Cargo.toml`, under `[workspace.dependencies]` | `sil-wl-lines = { path = "sil-wl-lines", version = "0.1.0" }` |
| `sil-node/Cargo.toml`, under `[dependencies]` | `sil-wl-lines.workspace = true` |
| `sil-node/src/node_registry.rs`, after the line of `Sha256Workload` | `.with(Arc::new(sil_wl_lines::LinesWorkload))` |
| `sil-node/src/preflight.rs`, in `fixture` | `"text/count-lines" => Ok(b"one\ntwo\n".to_vec()),` |
| `sil-node/src/tests/descriptors.rs`, in `wiring`, and its name in the `use` above | the entry below |

```rust
        (
            &TEXT_COUNT_LINES,
            "TEXT_COUNT_LINES",
            include_str!("../../../sil-wl-lines/src/lib.rs"),
        ),
```

The entry of `fixture` is a very small input. At start, a node computes it once and does not offer the workload
if that fails.

If your workload needs a model or another program, register it only when that file is present, as
`pdf_workload` and `embedding_workloads` do. A model is downloaded through `sil_model::ensure`, which checks its
SHA-256.

## 5. Run it on a local network

```bash
cargo fmt --all
cargo test -p sil-wl-lines
python tools/local_network.py
```

The first `cargo test` also adds the crate to `Cargo.lock`: commit that file too.

In a second terminal:

```bash
cargo run -p sil-node --example submit_job -- --workload text/count-lines --input README.md
```

The job ends with `Finalized`. Each fragment shows its count, as 8 bytes in hexadecimal, lowest byte first:
`3500000000000000` is 53. The counts add up to the number of lines of the file.

If the job does not move or shows `Failed`, read `target/local-network/node1/node.log`. A `preflight` line names
each workload with `ok` and the reason of a failure. No line for yours: it is missing from `node_registry.rs`.

## 6. Propose it

Run the checks of `v1-network/CONTRIBUTING.md`, then open two pull requests towards `dev`:

1. **In `v1-network`**: the crate, `Cargo.lock`, the generated files and the five additions.
2. **In `v1`**: the descriptor and its line in the table of [Workloads](../technical/workloads.md). Link the
   first pull request. The `workloads` check stays red until the maintainers have done their part below.

Write in the first one how you know that two different machines give the same result, how long a fragment takes,
and the name of the workload in English, and in French if you can.

**What the maintainers do**, because these repositories are private: the generated files of the API and the
website, the texts of the form, and the update of the Solana program, which only pays for workloads it knows.
Until then, your workload runs on a local network but cannot be paid.

Reuse an existing form (`ui.input`) and an existing kind of result (`ui.result`) if one fits. A new one needs
code in the API and the website, so say it in the issue.
