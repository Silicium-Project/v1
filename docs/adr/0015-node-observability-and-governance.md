# ADR 0015: node observability and network governance

Milestone: https://github.com/Silicium-Project/v1/milestone/1

**Status**: implemented on `dev` as of 2026-12-17: the signed batch collector and the governance stream are in `v1-api`,
the reports in `v1-network`, the `/gouvernance` page in `v1-web`. The milestone stays open: see the end of this
page for the criteria not yet executed.

## Goal

From `/gouvernance`, connect nodes, their links and their resources to the timeline of a job,
fragment and attempt. Keep the distinction between actor, observer, signed declaration and on-chain
confirmation.

## Collection contract

`POST /v1/observability/batches` receives an envelope with `node`, `payload` (the exact JSON bytes as a
string) and a hexadecimal Ed25519 `signature`. The signed domain is `sil/v1/observability\n` followed
by the payload bytes.

The versioned payload contains:

- `schema = 1`, `network`, `boot`, `sequence`, `at_ms`;
- `snapshot`: worker report, resources, version and build commit;
- `peers`: presence, linked keys, paths, RTT, scores and observed rates;
- `events`: sequence, boot, UTC, monotonic time, actor, job, fragment, attempt, event and parent
  identifiers, duration and structured details;
- `lost`: known losses of the session.

Linking a machine to an account is not required. A signature proves the origin of a report, not the
truth of the declared CPU nor that the node is allowed on the network. Identities are shown as
self-declared.

Bounds: 512 KiB per request, at most 256 events per envelope, 1 024 peers per snapshot, 4 096
declaring identities in the retained window. The routes remain subject to the existing HTTP limiters.
A node keeps its data while a report is not acknowledged.

## Local journal and resumption

The producing thread queues events without waiting for the network. A journal thread writes files by
atomic rename with disk synchronisation. The memory queue is bounded to 1 024 events and the directory
to 8 192 entries. Saturation or a write error increments the loss counter.

Every ten seconds the node prepares a signed, persisted batch before sending it. Earlier batches go
first; `persisted: true` is returned only after the SQLite commit, and the corresponding local events
are then deleted. Re-sends are deduplicated by `(node, boot, sequence)`; different content at the same
position is refused.

A persisted session marker reports an unclean stop. A normal stop waits for the journal to drain.
Events still in memory at a brutal stop can be lost: this uncertainty must not be presented as complete
coverage. Stage starts without an end, and peer observations, remain independent clues.

Offline re-sends up to thirty days are accepted; the future is bounded to five minutes. Monotonic clocks
measure local durations. Observed time and received time stay distinct; on their own they do not prove a
global order between machines.

## Instrumented events

- Accepted ledger events: publication, claim, renewal, release, submission, verification offer,
  attestation, finalization and cancellation.
- Start and end of execution, computation and verification, with durations and failures.
- Claim refusals with their reason, following existing deduplication.
- Connections, disconnections, direct or relayed paths and transfer attempts.
- Start and end of chain calls: escrow, slot, reputation, submission, penalty and transaction state.
  Endpoint secrets are not collected.
- Node start and stop.

Local and derived reputation, evidence, trust scopes and capacity are kept in the snapshot. On-chain
reads distinguish `pending`, `valid`, `absent`, `rpc_error`, `stale` and `not_configured`, keeping the
last known value on error.

## Storage and operator access

A separate SQLite database avoids copying telemetry on every account change. Default:
`<SIL_API_STORE>.observations`, configurable with `SIL_API_GOVERNANCE_STORE`.

`GET /v1/governance?from=<UTC ms>&to=<UTC ms>` returns a window of at most 24 hours, capped at 2 000
reports. `match=<exact identifier>` searches thirty days by node, job, actor or type through an index.
The inventory of latest reports is separate, so a silent node does not disappear because recent reports
filled the window. Answers are bounded to 16 MiB per set of reports and say when truncated.

Details are kept thirty days. Weighted hourly CPU and RAM aggregates remain up to ninety days. The
protected route `/v1/governance/evidence?node=...&boot=...&sequence=...` exports the original report
bytes and signature without rebuilding the signed JSON.

In dev, `SIL_API_GOVERNANCE_ACCESS=dev_vpn` and `SIL_API_NETWORK_ID=dev` replace the operator bearer
token. The TCP source address must be in `10.77.0.0/24`. Only a loopback proxy may supply an address,
through a single `X-Real-IP` that Caddy replaces with `{remote_host}`. A local request without this
provenance, an outside source, or a repeated or malformed header is refused. An old bearer never bypasses
the rule. All members of the dev VPN can read this view; there are no per-member roles. The configuration
refuses this mode in any other environment.

The website opens the graph automatically when it gets an authorised answer. No operator token is asked
or stored in VPN mode. Losing authorisation clears the displayed data, and closing the view clears local
state. Protected answers are `no-store`. Other environments keep the operator mechanism and do not become
accessible merely by being on a VPN. Node keys are still needed to sign collected reports.

The dev VPS sends to `http://127.0.0.1:8081`. Dev clients use the configured telemetry URL, otherwise
`https://dev.siliciumlabs.org`. `SIL_OBSERVABILITY_URL` sets an explicit address.

## Governance page

- Graph of directed observations, relayed paths, presence and silence.
- Keyboard and mouse selection of a node or a link.
- Resources, available CPU history and separate reputations in the panel.
- Search of node, job or event, and a timeline of actors and observers, paged by 50 events; changing page
  pauses the view without truncating exported events or changing evidence identifiers.
- Filtering by role and state, pause, period and time replay.
- Export of the window, with visible loss counters and sequence gaps.
- Grouping of large graphs without losing members; expansion and paging by groups of 100 nodes,
  accessible list and kept selection.

The graph shows the available observations, not an omniscient inventory. Old or not updated nodes have no
telemetry. The view replaces no protocol rule and takes no allocation decision.

## Qualification

The `governance` workflow checks Go (`vet`, tests with the race detector), the website (types, tests,
build), Playwright against a real API and SQLite, then a job between three real nodes with a Go collector
and recovery of a failed send. A second scenario checks recovery after a node restart.

Collector tests cover signatures, tampering, replay, sequence conflicts, persistence, concurrency,
retention, full database, clocks, backlog and access refusal. Playwright covers graph, timeline, replay,
keyboard, mobile, non-persistence of the secret and WCAG A/AA checks.

Deployed Playwright tests use `E2E_DEPLOYED=1`, `E2E_BASE_URL` and `E2E_DEPLOYED_VPN=1` for VPN mode, or
`GOVERNANCE_E2E_TOKEN` where a bearer is still used. `E2E_PROXY=socks5://127.0.0.1:18080` allows access
through an SSH tunnel. `E2E_INSECURE_TLS=1` is only for explicit qualification of the old
internal-certificate endpoint; it does not qualify the certificate of the new domain.

The existing network campaign already tests a lost worker, a silent verifier, late reconnection and
simulated chain errors. These are test scenarios, not proof of a failure injected on the VPS.

The systemd watchdog of the collector depends on a bounded SQLite read; it does not replace external
monitoring of the VPS. The browser load qualification uses 503 signed synthetic identities, not 503 real
machines. VPN tests use two local proxies for allowed and refused sources; the deployed qualification
must then check the real Caddy.

## Availability of process resources

Snapshots add RSS, virtual memory, swap and cumulative process I/O, with an availability state. On Linux,
storage bytes come from `/proc/self/io` and exclude reads served from the memory cache. On other supported
systems the source is `sysinfo_process` and keeps the OS counter semantics. Rates use a monotonic
interval of at least one second; the first sample, unavailability and a counter reset are not shown as a
zero rate. A reused sample keeps its real date. An old version is marked "not collected". The values
describe the process, not a per-task accounting.

The milestone stays open until the criteria not yet executed are established, notably coverage of physical
clients, qualification of the new domain, external supervision and the remaining failure scenarios. A
green CI does not validate a path that was not tested on the deployed environment.

Delivery also applies the dependency check before deployment. The crypto guard qualifies the versions and
compiler used by the components and the chain, and the same documented exceptions apply to `deny` and
`audit`. The qualification does not cover custom builds outside these conditions.
