# Logs

What each component writes, where it goes, which fields it carries, and what a level means. Read from the
code on `dev` (2026-12-21). For what to look for when something breaks, see [failure modes](failure-modes.md).

## Where the logs go

| Component | Library | Output | Format | Setting |
|---|---|---|---|---|
| Node (`sil-node`, `silicium-node`) | `tracing` (`sil-telemetry`) | standard error | text, or JSON with `[log] json = true` | `[log] level`, `SIL_LOG_LEVEL`, `SIL_LOG_JSON` |
| Node on the server | same | systemd journal (`journalctl -u silicium-node`, or `silicium-node-dev`) | same | the unit in `infra/systemd/` |
| Node in the desktop app | same | `node.log` in the data folder, appended by the service (`sil-daemon`); the **Journal** tab shows its last 64 KiB | text | — |
| Desktop service (`sil-daemon`) | `tracing` | standard error | text | `RUST_LOG`, default `info` |
| API | `log/slog` | standard error, then the systemd journal (`journalctl -u silicium-api`) | text, or JSON with `SIL_API_LOG_JSON=true` | — |
| Website | browser console | the visitor's browser | — | — |

The node also keeps a separate **observation journal**: signed events on disk, sent to the collector of
[ADR 0015](../adr/0015-node-observability-and-governance.md). It is a record of what the node did, not a log;
its gaps are themselves logged (`observation not persisted; event sequence gap`).

## Fields

**Node.** Each line has the time (UTC), the level, the module that wrote it (`target`, for example
`sil_node::ingest`), the message, then named fields. In JSON, the fields are in `fields`. The fields used
most are:

| Field | Meaning |
|---|---|
| `error` | the error, as text |
| `peer`, `address` | the peer id and the multiaddress involved |
| `job`, `fragment`, `attempt` | the work involved |
| `workload` | the workload id (`batch/embed`…) |
| `reason`, `cause`, `detail` | why something was refused or abandoned |
| `tour` | the catch-up round |
| `tx`, `status` | a chain transaction and its state |

**API.** Every request writes one `request` line with `id` (random, also sent to the client in the
`X-Request-Id` header), `method`, `path`, `status` and `ms`. An error page shown to a user can be matched to
its line through the request id. Other lines: `listening` (address, node URL, registration open or not) at
start, `shutting down` at stop, `panic in handler` with the path, `unexpected error`, and the
governance stream errors.

## Levels

| Level | Meaning | Examples |
|---|---|---|
| `error` | Something the operator must look at: data not saved, a service stopped, a workload that cannot be offered | `événement accepté mais non persisté`, `API de contrôle arrêtée`, `workload non offert : preflight en échec` |
| `warn` | The node goes on in a degraded way, or a setting limits what it does | `aucune chaîne configurée…`, `mode testnet…`, `embedding non offert par ce nœud`, `tour de rattrapage abandonné : trop long` |
| `info` | Normal life of the node: start, stop, settlements confirmed, peers | `règlement confirmé` |
| `debug` | Detail to follow one peer or one connection; off by default | `connexion sortante échouée`, `réservation de relais impossible`, hole punching attempts |
| `trace` | Not used on purpose; reserved for investigations | — |

In the code of `v1-network` on 2026-12-21: 12 `error!`, 30 `warn!`, 27 `info!`, 31 `debug!`, 1 `trace!`
calls. The API: 7 `Error`, 3 `Info`, 4 `Debug`.

## What is never logged

- Secrets: the node seed, tokens, private keys. The sensitive types of `sil-crypto` print a masked value
  when formatted for debugging.
- The full Solana RPC URL, which can carry an API key: the chain adapter removes URLs from errors before
  they are logged (`redact_urls`, `v1-chain#12`).
- Job inputs and results: only their identifiers and sizes.

## Language

The node logs in French; the API and the observation journal in English. Messages are quoted as written in
[failure modes](failure-modes.md), so a search in the logs finds them.

## Known gaps

- `node.log` in the desktop app is appended to and never rotated: it grows until the user deletes it.
- The node has no request identifier shared with the API: an API `request` line and the node line it caused
  are matched by time only.
- The levels above are a convention read from the code; no test or lint enforces them.

These gaps are also in the [technical debt log](tech-debt.md).
