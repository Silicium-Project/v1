# Validation of external input

Every place where data from outside enters the system, what is checked, what happens when the check fails,
and where the invalid cases are tested. Read from the code on `dev` (2026-12-21). The details are in the pages
linked in each section.

**Principle.** Data is checked where it enters, before it is parsed further or stored, with a size limit
first. An invalid input is refused with a stable error; it is never partly applied. Nothing from outside is
trusted because of where it comes from: a peer, a browser and the chain are all checked the same way.

## Entry points

| Entry point | Comes from | Checked | When it fails | Invalid cases tested in |
|---|---|---|---|---|
| Node configuration (TOML file and `SIL_*`) | the operator | unknown keys refused; each value typed and bounded; bootstrap peers pinned by id; a control API off the loopback needs a token file; `[chain]` needs an `http(s)` RPC, a program and a payer or a relay; `free_work` refused with `[chain]` | the node does not start and names the field | `sil-config/src/tests.rs` (6 refusal tests) |
| API configuration (`SIL_API_*`) | the operator | node URL must be `http(s)`; token file must have the `read` and `submit` scopes; session length 1 to 720 h; `dev_vpn` only on the `dev` network | the API does not start and lists every problem | `internal/config/config_test.go` |
| Signed events and job specs | other nodes, the API | canonical CBOR only, size checked before parsing, nesting at most 32; signature with a domain per kind; author, job and fragment must exist and be consistent; forked authors detected | **reject**: not stored, not relayed, the sending peer is penalised | `sil-codec` (5), `sil-ledger/src/tests/security.rs` and others (20) |
| Gossip messages | other nodes | size (`max_message_bytes`, 64 KiB), live time window, already seen; rate per peer (120 burst, 40/s) | **reject** or **ignore**; over the rate, dropped | `sil-net` (12) |
| Connections | the internet | 256 established, 4 per peer, 16 per public IP, 64 pending | refused | `sil-net` |
| Content (inputs, results) | other nodes | the content manifest must match the requested id (SHA-256 Merkle tree); 256 KiB chunks; disk quota (`max_content_bytes`) | the chunk is refused, the next peer is tried | `sil-content`, `sil-transfer` |
| Job inputs of a workload | requesters | maximum input per workload (4 KiB to 32 MiB, see [workloads](workloads.md)); batch containers: at most 65 536 records of 8 MiB; batch options checked per operator (`sil-batch/src/options.rs`) | the job or the batch is refused | `sil-batch` (8), `sil-workload-spec` |
| Untrusted files (images, PDF) | requesters | parsed inside WebAssembly, with memory and time limits | the fragment fails; the node keeps running | [ADR 0011](../adr/0011-wasm-file-parsing-on-windows.md), parity tests of `sil-render-wasm` |
| Control API of the node | local clients, the API | bearer token with scopes; rate limit on requests and on wrong tokens; body size | `401`, `403`, `429`, `413` | `sil-control-api` (5) |
| API requests | browsers, the desktop app | JSON with unknown fields refused; body at most 4 KiB (account, devices), 128 KiB (jobs), 512 KiB (governance), 64 KiB per event; e-mail at most 254 characters and parsed; password 12 to 128 characters; upload quota 512 MiB per account and day; rate limit per address; cross-site state changes refused | `invalid_input` (400), `too_large` (413), `rate_limited` (429), `unauthenticated` (401) | `v1-api` (34 tests of invalid or refused input) |
| Answers of the node to the API | the node | at most 1 MiB for JSON, 64 MiB for an input or archive, 256 MiB for an image | the request fails with `node_unavailable` or `node_rejected` | `internal/nodeclient` |
| On-chain state | the Solana RPC | the escrow account must exist and belong to the program; a fragment already settled is refused | `404`, `400` (`fragment déjà réglé`) | `v1-chain/program` (9 refusal tests) |
| Website forms | visitors | types and bounds in the browser, for comfort only; the API checks again | message in the form | `v1-web` unit and end-to-end tests |

The counts are the number of test functions whose name says they check a refusal or an invalid input
(`refused`, `rejected`, `invalid`, `bad`, `tampered`, `rogue`…), counted on 2026-12-21. They show where the
invalid cases are covered, not that every case is.

## What is not checked

- **The meaning of a job input.** A file of the right format and size is computed, whatever it contains.
  Do not submit private data ([privacy](../security/guarantees.md#6-privacy)).
- **Workloads other than rendering and PDF text** parse their input outside WebAssembly; they were not
  examined for hostile files ([technical debt](tech-debt.md)).
- **The website** trusts nothing it sends: every rule of the forms is checked again by the API.

See also: [failure modes](failure-modes.md) for what the user sees, [network protocol](protocol/network.md)
and [ledger](protocol/ledger.md) for the message rules, [control API](../security/control-api.md).
