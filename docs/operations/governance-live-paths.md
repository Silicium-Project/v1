# Graph, observed flows and task paths

The `/gouvernance` page places nodes by attraction and repulsion from the declared connections.
Positions stay the same while the topology does not change. Distances are neither geography nor RTT.
Large networks are grouped; internal flows are counted and links between groups projected.

The collector keeps signed reports and pushes new arrivals on `/v1/governance/stream`. The initial
cursor is taken before the window is read, so resumption has no hole; the browser deduplicates. Reads are
bounded and indexed; a retention gap forces an explicit reload. A counter table keeps monotonic cursors
without changing the eight columns of the existing journal, so the old API binary can be restored.

## Reading the traffic

Animations and selected paths show instrumented events, not an IP packet capture. The 60-second counters
use declared sizes and timestamps. A missing size stays unknown; a measured zero stays zero. Failed
transfers are distinguished. The shown rate is partial: it covers neither all bytes of the interface nor
all protocols.

The effective cadence depends on the nodes publishing reports, then on an incremental read of the
collector at most once per second. The interface reports interruptions and retries; an old collector
without SSE keeps periodic refresh.

## Reconstructing a task

Enter the exact identifier and choose to reconstruct the path. The search loads the reports kept over 30
days without replacing the current network view. Fragment and attempt filters separate branches, failed
attempts included. Selecting a step pauses the graph at its reception or observation date; the export
keeps the events and the references to signed evidence.

`actor` is the author of the action and `observer` the node reporting it.
`gossip_received.detail.peer` is the peer that actually passed the envelope to the receiver;
`origin_peer` remains the gossip publisher. The business author never replaces the intermediate peer. The
`parent`, `claim_event`, `submit_event` and `verifier_events` references are kept. Clocks of different
machines are not read as proof of causal order or latency.

Old reports do not contain the intermediate peer lost by the old instrumentation, and no path is invented
afterwards. Losses, a truncated window and missing references are shown. The graph bounds the number of
drawn flows, while timeline and export keep the other loaded observations.

## Qualification performed

- Web: 353 unit tests, TypeScript check, build and 12 Playwright tests on a real local collector with
  SQLite and signed reports; success, failure, filtering, export, replay, keyboard and accessibility.
- API: full Go suite with the race detector and go vet; resumption, retention, cursor limits, access
  refusal and an HTTP/2 stream kept after an idle period.
- Network: 55 sil-net tests and 119 sil-node tests; four initially ignored tests, among which the two
  collector tests were run explicitly and passed.
- Real local path: three libp2p nodes, a simulated FakeChain without Solana payment; one task with
  publication, claim, computation, submit, verification and finalization. A further check verifies that
  downloads are attributed to their task, fragment and attempt. The browser rebuilds 64 steps and 21 hops
  with no missing reference for that sample.
- Lab: eight nodes and their relay updated with the clean image `localhost/silicium-node:dev-flow2`,
  keeping volumes and distinct NATs. This does not update other installations.

Traces and screenshots are in the qualification checkout `v1-governance-followup/outputs/qualification/flow-*`.
Synthetic fixtures are limited to localhost; they are not injected into the dev collector.

## Dev delivery

The components were proposed in `v1-web#2`, `v1-api#1` and `v1-network#3` (the last one depends on the
DCUtR branch of `v1-network#2`).

The `governance` workflow can be run with the input `deploy_dev=true` after the component pointers are
published. Deployment depends on the functional and multinode qualifications; it targets only API and web
in the development environment. It keeps installers and repositories on the server, backs up API and web,
then checks private HTTPS, VPN access without a token and SSE flush through Caddy. An error triggers a
restore. Binaries of other nodes are updated separately.

## Responsiveness of the live view

The live view asks for and keeps the latest 200 reports; the inventory keeps the other nodes, silent ones
included. The cap is signalled and no collector report is deleted. Period selections and task searches
keep the historical window up to 2 000 reports, with a truncation warning. The stream resumes from the
same cursor whatever the initial size.

Reports are immutable on the interface side (shallow reactivity), JSON details are generated only when
opened and paths computed only after a task is selected. Received events are not reprocessed when the live
clock advances.

Local Playwright measure on the same real sample of 360 reports and 11 nodes: display 1125 → 360 ms,
browser work over ten seconds 1.39 → 0.28 s, JS heap 33.9 → 9.7 MB; initial JSON 7.55 → 4.28 MB. A single
local measure, not representative of VPN latency; captures and measures are in
`outputs/qualification/governance-*-local.json` of the qualification checkout.

Check of the dev site after deployment (workflow 46711577887): stream connected, incremental reception
without full polling, 11 nodes, no token and no JavaScript error. As the local VPN had no address at that
time, the check went through an SSH tunnel to the private address of the VPS with valid TLS; it does not
qualify the VPN connectivity of the laptop. On this real path, browser work went from 1.13 to 0.53 s and
the JS heap from 45.6 to 11.6 MB. Opening times of 1.3 and 1.5 s include different transfers and caches
and are not a controlled measure of start-up.

## Lab management

The user service and the `sil-nat-lab start|stop|status|scale N` commands are described in
[infra/podman](../../infra/podman/README.md). The wanted number (0 to 16) is durable; identities, data
and independent NATs are kept when scaling down. Eight simulated tests and the real cycles 8 → 9 → 8 and
stop/start validate the management. Rules are checked with nft before being applied and repaired after a
partial interruption. The collector tunnel is now an associated persistent unit, configured locally with
no embedded key.

After a laptop restart the `sildev3` VPN was absent. The tunnel waits for it; some telemetry queues
saturated and report losses. Traces are not erased, and healthy containers must not be read as complete
collection. Reactivating the VPN needs local administrator rights; no root access to the VPS is needed.

### After the VPN came back

Private connection and tunnel were restored. The live Playwright check confirms HTTPS on 10.77.0.1, the
SSE stream, reception without full polling, no extra token and no JavaScript error. The lab, scaled to 16
nodes meanwhile, keeps that number. The final reading checks the 16 identities through their local APIs:
reports aged 0.5 to 11.4 s, relay 0.9 s. Queues resumed draining; the losses of the interruption remain
declared.

The signals of the wake-up and resize commands were broadcast to the children of the service. They now
target only the main process of the manager (`--kill-whom=main`). A regression test covers the start and
scale commands; the real test keeps the PIDs of the 16 nodes, the relay and their conmon monitors during a
wake-up. Traces: `outputs/qualification/vpn-resume/`.

## Readability of the network and RPC errors

The general view no longer shows the mesh or permanent arrows: at most eight one-off exchanges are
animated, grouped by link. Selecting a node shows up to twelve contextual links; a task shows its paths
grouped by directed pair (32 at most). Dense identifiers appear on hover, keyboard or selection. Details
scroll in a bounded panel and the timeline separates activity and incidents, network, blockchain calls and
all events. Errors stay visible in the activity view; raw events and exports are kept.

The measured cause of the repeated errors was missing RPC name resolution in LAN namespaces without DNS:
their regenerated hosts files no longer held the needed names. The manager repairs these shared entries at
start and during reconciliations, refreshes resolution through the laptop and checks their presence in
`status`. A `getSlot` check from a node network answers HTTP 200. Before the fix, 1278 errors in the
initial sample. After it, a complete window of 242 reports over five minutes with 1095 successful RPC
calls, no failed RPC or task. Historical errors are kept; colours were not altered artificially.

Local qualification: 353 web tests, build and TypeScript, 12 Playwright, eight manager tests and a preview
with the 19 retained real reporters. The lab stays at the number asked by the operator (six workers during
this reading). Traces: `outputs/qualification/governance-readable-*`, `readable-real-*`, `rpc-recovery-*`.

The network provenance test also read temporary `event-*.tmp` files during their atomic rename, which
caused a race in CI. The test reader now takes only finished `.json` events, with a regression case.
Business assertions are unchanged; both tests with a real collector pass locally. Node production code and
the installed image are unchanged.

Arrival animations use the identities resolved across the whole window, even when the sender does not
appear in the incoming SSE batch. Only newly received events are animated, not duplicates. A unit test
covers this and Playwright checks that animated dots appear.

The animation test waits for the stream to resume after the initial purge of the fixture, then publishes a
separate new message. Reports reloaded from history trigger no animation. The test also passes on a fresh
database, within the twelve Playwright paths.

### New limit at sixteen nodes

After the healthy reading at six workers, going to sixteen workers reproduced incidents: HTTP 429 from the
public RPC shared by the laptop address. The network fix `4af4407` reduces availability reads from 2 to 10
seconds, separates them from presence and adds a growing delay after failure up to 60 seconds. Claim reads
stay fresh. The 119 node tests pass. The earlier 1095 successes describe only the six-worker window; they
do not qualify sixteen workers.

Starting the light relay also checks for the ONNX runtime before downloading any model. Without a runtime
in the image it continues at once without embedding, instead of downloading an unusable model before
publishing its first telemetry (`dc91596`).
