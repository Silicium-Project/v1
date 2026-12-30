# Node internals (`sil-node`)

One process composes the network, the ledger, the content store, the workloads, the chain adapter and
the control API. The crate is a library shared by two programs, both named
`silicium-node`: the one built in `v1-network` has no chain, the one built in `v1-chain` (`chain/node`) settles on
Solana and is the one we distribute.

## Loops

| Loop | Role |
|---|---|
| ingest and gossip | validate, store and relay events; catch up; re-announce active jobs |
| worker | choose, claim and compute fragments; keep leases |
| verifier | offer, rank, verify and attest |
| finalization | build certificates |
| settlement | send settlements, directly or through the relay |
| presence, probes, telemetry | peer state, peer probes, machine state |

## Capacity

Concurrent tasks are bounded by the number of cores and by the reputation of the node. A node offers a
workload only if its dependencies are present and its preflight passes; `--preflight` reports each
one.

## Chain time

Claims are ordered by a recent Solana slot signed by their author and bounded on reception. A node
that cannot read a slot accepts no claim, so the availability of the RPC matters.

## Data folder

`node.seed`, `control.token`, the ledger segments, the content store and the settlement outbox. Back
up the seed.
