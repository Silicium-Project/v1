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
