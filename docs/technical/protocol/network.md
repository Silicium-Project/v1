# Network (`sil-net`)

libp2p over TCP and QUIC, Noise and Yamux. The crate knows neither the ledger nor the storage: the
node passes it a message validator and data providers.

## Identity and namespaces

The libp2p identity is derived from the node seed for the network purpose only; it is independent of
the ledger key.

A namespace (`network_id`) separates networks. The empty namespace is production. A named one, such
as `dev`, changes topic names, protocol names and the Kademlia protocol, so two namespaces neither
discover nor talk to each other. Production keeps the default `/ipfs/kad/1.0.0` Kademlia name.

## Reaching nodes behind NAT

Bootstrap peers also act as relays: a node reserves a circuit there. DCUtR then tries to upgrade a
relayed connection to a direct one (hole punching). AutoNAT checks reachability, UPnP asks the router
to open the port, and QUIC is preferred because hole punching works better over UDP.

## Gossip topics (production names)

| Topic | Content | Maximum size |
|---|---|---|
| `sil/v1/presence` | roles, load, workloads | 512 B |
| `sil/v2/presence` | signed presence with addresses | 1 KiB |
| `sil/v1/announce` | new jobs | 40 KiB |
| `sil/v1/jobs/0` … `15` | events of jobs where `job_id[0] % 16 = n` | 40 KiB |
| `sil/v1/probes` | signed peer probes | |

Sixteen fixed shards rather than one topic per job: gossip scoring needs topics known in advance,
and per-job topics would let anyone create them without bound.

## Validation before relay

Every message is checked before it is relayed: **accept**, **reject** (objectively invalid, the sender
is penalised) or **ignore** (useless or premature, no penalty). Messages outside the live time window
are not relayed, and identifiers already verified are remembered (bounded).

## Re-announcement

A node periodically re-announces the head of active jobs, so a late node learns them.

## Catch-up and content

- Ledger catch-up is a point-to-point request, by author sequence or by cursor in the peer's
  acceptance order, at most 64 events per answer. A peer whose ledger is busy says so.
- Content is served in 256 KiB chunks. Kademlia is only a provider registry.

## Limits

| Resource | Burst | Per second |
|---|---|---|
| gossip messages per peer | 120 | 40 |
| catch-up requests per peer | 10 | 2 |
| content requests per peer | 64 | 32 |

Connections: 256 established, 4 per peer, 16 per public IP address, 64 pending incoming. Every limit
refuses or drops; nothing is queued without bound.
