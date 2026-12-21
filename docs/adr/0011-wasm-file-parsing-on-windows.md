# ADR 0011 — Analysing untrusted files in WASM on Windows

**Status**: implemented in the node, on `dev` as of 2026-12-17, with a larger scope than decided: the whole
rendering and the PDF parsing run in WASM, not only the parsing. The desktop app bundles both `.wasm` modules
(`v1-desktop` `tauri.conf.json` resources). See "State of the code".

## Context

On Linux, rendering runs in a strong sandbox (landlock, resource limits, `sil-sandbox-launch`). On Windows,
isolation is "best-effort": only the stop of the process tree is guaranteed. The remaining risk is a bug in the
parsing of an untrusted file (`.cfg` scene, image).

## Decision

On Windows, the parsing of untrusted files runs in a WASM module, not in the native process. The module has no
access to the file system, the network or the clock, and receives memory and time limits. A parsing bug stays
confined to the module.

- The crate `sil-render-wasm` holds this module. The test `tests/raytracer_parity.rs` checks that the WASM result
  is identical to the native rendering.
- The Windows node calls the module for parsing, then passes the validated data to rendering.
- Linux keeps the existing sandbox.

## Consequences

- The current limit ("an unverified render is not isolated on Windows") disappears once the module is in place for
  all the workloads concerned.
- Cost: WASM rendering is slower than native. Result parity is a condition, not speed.
- Rendering itself can stay native if only parsing is isolated; to be decided from measurements.

## State of the code (2026-12-17)

Checked against `v1-network` `fbb62a3`, the revision pinned by `dev`.

- `sil-render-wasm` runs the render engine as a WASI preview 1 module under wasmtime: no network, no file system, no
  environment, bounded memory (256 MiB per instance in the node), a wall-clock limit per block (interrupted by
  epoch) and a bounded output. Isolation is the same on Windows, Linux and macOS. Tests cover the missing network,
  a write attempt, the memory limit, runaway output, a slow engine, and pixel-exact parity with the native render
  (`tests/raytracer_parity.rs`, `tests/wasm_engine.rs`).
- In `sil-node`, an engine configured with a `.wasm` file is registered through `WasmRenderer`. A native engine is
  offered only on Linux (landlock); elsewhere the node refuses to offer native rendering.
- PDF text extraction (`batch/pdf-text`) runs in WASM too (`sil-pdf-block.wasm` through `sil-wl-pdf`); without the
  module the node does not offer it.

## Former open points, as settled in the code

- Workloads moved to WASM: rendering and PDF text. The other workloads were not examined for this update.
- Engine: wasmtime with WASI preview 1.
