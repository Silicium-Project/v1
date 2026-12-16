# Podman installation and dev NAT lab

Local image: `localhost/silicium-node:dev-1.1.27` (about 156 MB), default user 10001. It holds the
qualified binary and public certificates: no identity, data, VPS configuration or key. Identities are
created in the `/data` volume at start. Optional models and engines are not embedded; the node reports
unavailable workloads and can download missing models. The lab qualifies the network, not every workload
nor on-chain settlement.

From the repository root, build with the Linux artifacts of dev release run 46357165787:

```sh
mkdir -p outputs/podman-build
cp infra/podman/Containerfile outputs/podman-build/
cp outputs/qualification/release-linux-final/silicium-node outputs/podman-build/
sha256sum outputs/podman-build/silicium-node
# expected: a55a7c3d6ea58f11a2a03d0f79603b14b22e67908869054acf87bcc8ba869c5a
podman build -t localhost/silicium-node:dev-1.1.27 outputs/podman-build
podman build -t localhost/silicium-nat-lab:1 -f infra/podman/Containerfile.router infra/podman
```

For a simple installation, mount a persistent directory readable by UID 10001 with its `node.toml`:
`podman run --userns=keep-id:uid=10001,gid=10001 -v "$PWD/node-data:/data:Z" localhost/silicium-node:dev-1.1.27`.
The dev settings and bootstrap identity are those of the desktop client
(`apps/desktop/src-tauri/src/node_config.rs`). Never share a volume between nodes.

## IPv4 lab

Requirements: rootless Podman with netavark, active dev VPN, no conflict with 172.29.0.0/24 and
10.210.0.0/16. The collector is reached through an authenticated SSH tunnel over the VPN, listening only
on the VPN address of the laptop:

```sh
ssh -N -o ExitOnForwardFailure=yes -L 10.77.0.3:18089:127.0.0.1:8081 <operator>@10.77.0.1
# In another terminal:
python3 infra/podman/nat-lab.py 8
```

The script creates a WAN relay 172.29.0.2 connected to the dev bootstrap, then eight internal LANs and
eight independent nftables routers, NATed to 172.29.0.11 to .18. No node port is published. Direct traffic
to neighbouring LANs is blocked; each node namespace filters input that would bypass its router. Nodes use
the WAN relay to test NAT traversal without relying on the router's hairpin. Each node is limited to
192 MiB and 0.25 CPU. The lab runs as root **inside rootless user namespaces**, to mount volumes owned by
the host user. The installation image keeps its unprivileged user.

Persistent data and keys: `outputs/nat-lab/` (local only). The script fails on a name collision and leaves
resources for diagnosis. Do not run it again on an existing lab.

```sh
podman ps --filter label=silicium.lab=nat
podman logs sil-nat-node-1
podman exec sil-nat-router-1 nft list ruleset
podman kill --signal SIGINT sil-nat-node-1
podman start sil-nat-node-1
```

To stop or remove only the lab resources, keep the data, then remove containers before the networks
labelled `silicium.lab=nat`. The image stays available. The SSH tunnel must stay active for reports to
reach the collector; when it stops, reports wait on disk.

## Persistent management

`nat-lab.py` is the initial, non idempotent creator: do not run it again on the existing lab. The
idempotent controller uses the same names, networks and `outputs/nat-lab/` directories. It removes no
container, network, volume, identity or data.

Install and enable the user service (rootless, no `sudo`) from the repository root:

```sh
infra/podman/sil-nat-lab install
sil-nat-lab status
sil-nat-lab start
sil-nat-lab stop
sil-nat-lab scale 9
sil-nat-lab scale 8
```

The wanted number is saved in `outputs/nat-lab/managed-state.json`, separate from the creation manifest.
It is limited to 0 to 16 and is 8 without managed state. Scaling up adds internal LANs `10.210.N.0/24`, a
NAT router at WAN address `172.29.0.(N+10)` and a `node-N/` volume. Scaling down stops the highest indexes
with SIGINT and keeps containers, networks and volumes for later. `scale 0` stops the whole lab without
erasing data.

`silicium-nat-lab.service` starts with the user manager, supervises reconciliation and resumes containers
after a restart of the service or machine. At each start it checks containers through Podman, recreates
missing network namespaces, then reapplies routes and nftables rules. It uses no recorded PID. `status`
checks expected nodes, absence of extra nodes, routes and NAT filters. Stopping sends SIGINT to nodes in
parallel with a 55-second delay, then cuts namespaces and routers that hold no application data. Volumes
stay intact. The manager is isolated from conmon processes: restarting it does not kill them. An
inconsistent old Podman state after an interruption is reconciled and checked before a successful stop is
reported.

The tunnel `silicium-nat-collector.service` follows the lab: started and stopped with it, restarted on
failure. It uses an unprivileged SSH account and reaches the VPS by its VPN address. The system VPN profile
is managed separately. Configure `~/.config/silicium/nat-collector.env` (mode 600) before installing:

```ini
SIL_LAB_SSH_KEY=/path/to/ssh_key
SIL_LAB_SSH_HOST_ALIAS=host_already_verified_in_known_hosts
SIL_LAB_SSH_DEST=operator@10.77.0.1
SIL_LAB_COLLECTOR_BIND=10.77.0.3:18089
```

The key stays in its protected file, never in the image or repository. Without this file the tunnel is
skipped and nodes can start. Without VPN or tunnel, reports pile up to the queue capacity, then losses are
reported: retention is not unlimited. `status` separates the lab state from the tunnel process; healthy
containers do not prove telemetry delivery.

## Historical lab result

Eight identities found in the real collector, reports seven seconds old, 5 to 10 declared peers each;
Playwright on the VPN site shows twelve nodes. The eight distinct NAT addresses were checked in the relay
logs. Local TCP port 4011 is reachable, the neighbouring LAN port times out. Relayed connections work.
Several DCUtR events fail with `AttemptsExceeded(3)`: general hole punching success remains to be
diagnosed. Successes towards the desktop do not prove success between the eight NATs.

Local evidence: `outputs/qualification/nat-summary.json`, `nat-source-check.json`, `nat-isolation.json`,
`nat-dcutr.json`, `nat-browser-result.json`, `nat-governance.png`. This software lab shares one host and one
Internet access; it qualifies neither IPv6 nor the NATs of several physical operators.

## Image with the DCUtR fix

The identity fix is proposed in [v1-network #2](https://github.com/Silicium-Project/v1-network/pull/2). To
build a local image from the currently selected `network` component, with Solana support:

```sh
python3 infra/podman/build-local-dev.py
# On a new lab (free names):
SIL_NODE_IMAGE=localhost/silicium-node:dev-dcutr2 SIL_NODE_VERSION=1.1.27-dcutr2 python3 infra/podman/nat-lab.py 8
```

The builder requires Rust 1.99.1 and cached Cargo dependencies, temporarily uses the local sources of the
network component, restores the chain lock and puts no key in the image. The binary states the network and
distribution commits; the image carries the network commit as an OCI label. It is a local validation build,
distinct from the optimised release artifact. The 1.1.27 release image is kept.

On this laptop the old temporary tunnel was replaced by the persistent user unit. The `sildev3` profile
must be active with the configured address. No VPS change is needed.

## Dev chain and lab incidents

The lab now configures the same chain as the dev desktop client (Solana devnet RPC, program
5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx, dev HTTPS relay). As internal LANs have no DNS, the script
resolves the RPC IPv4 on the laptop and adds the names to the namespace at start; recreate the lab if the
RPC address changes. The VPN must reach 10.77.0.1. The previous default, without a chain section, produced
`transient_error` on escrow and slot validations; it was not a hole punching failure.

Red RPC alerts cover five minutes of history and can persist after a fixed restart. Earlier unclean stops
and lost observations are kept as evidence of coverage; they are not erased to turn the graph green. New
containers use SIGINT for a clean stop. Execution roles are not enabled by this network configuration fix.

Extending the chain configuration to the nine lab processes exposed HTTP 429 from the public RPC and the
128 process/thread ceiling of the relay. This chain load is not qualified with the default public endpoint:
share or bound reads and backoff, or provide a sized endpoint, before a task campaign. Raising only the
thread limits does not fix the RPC limit.

## Service qualification

Seven unit and functional tests simulating Podman check resizing, preservation of configuration and
identity, collisions, namespace recovery and waiting for the end of a stop. The user service was installed
and its unit checked with `systemd-analyze --user verify`. Real tests: 8 → 9 → 8 nodes, a distinct internal
LAN 9, then a full stop and restart. Fingerprints of the nine identities and configurations are unchanged;
eight nodes and their relay are left active, the ninth stopped with its data. The last full cycle took about
50 s for a clean stop and 22 s for start with route and filter validation. Local traces:
`outputs/qualification/lab-service-cycle.json`.

To rebuild the image expected by default by the manager:
`SIL_NODE_IMAGE=localhost/silicium-node:dev-flow2 python3 infra/podman/build-local-dev.py`, then build the
router with the matching Containerfile. The image holds no identity or laptop configuration; each node
mounts its own data directory. The local service uses the installation checkout: keep that directory or
reinstall the service from the new checkout when moving it.

Wake-up commands explicitly target the main process of the manager only (`--kill-whom=main`); node and
conmon processes receive no reconciliation signal. A test prevents broadcasting the signal to the whole
service again.
