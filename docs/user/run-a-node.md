# Run a node

Most people should use the [desktop application](desktop-app.md), which embeds the node. This page is
for servers and tests. Payments are on Solana devnet: no real money.

## Which binary

| Binary | Source | Use |
|---|---|---|
| `silicium-node` | `chain/node` | node with Solana settlement; the one in the packages and the desktop app |
| `silicium-node` | `network/sil-node` | network tests without a chain; refuses a `[chain]` section |

Both programs have the same name: check which folder yours was built in.

A node without a `[chain]` section settles nothing and claims no paid work.

## Start

```bash
silicium-node --config node.toml --roles worker,verifier
```

`worker` computes, `verifier` checks the work of others.

| Option | Effect |
|---|---|
| `--config <file>` | configuration file ([reference](configuration.md)) |
| `--roles <list>` | `worker`, `verifier`, comma separated |
| `--public-key` | print the node public key and exit |
| `--preflight` | test every workload this node could offer and exit |

## Minimal configuration

```toml
data_dir = "data"

[network]
listen = ["/ip4/0.0.0.0/udp/4001/quic-v1"]
bootstrap = ["/ip4/203.0.113.10/udp/4001/quic-v1/p2p/<peer id>"]

[control]
bind = "127.0.0.1"
port = 8750
```

Replace the bootstrap address with the one of the network you join.

At first start the node creates `data/node.seed`, its identity, and `data/control.token`, the access
token of its local API. **Back up `node.seed`**: it is your identity and the key that earns. Keep the
data folder readable by the node user only.

## Workloads

A node offers only what it can execute, and logs what it does not offer. Run `--preflight` to see why.

- **Rendering** needs a render engine declared in `[render]`.
- **Embedding** needs ONNX Runtime next to the binary; the model is downloaded from Hugging Face at
  first start and checked against its SHA-256.
- You can disable workloads with `workloads_disabled`.

The list of workloads is in [contracts/workloads](../../contracts/workloads/).

## Local control API

```bash
curl http://127.0.0.1:8750/health
```

```bash
curl -H "Authorization: Bearer <token>" http://127.0.0.1:8750/v1/peers
```

Routes and rights: `GET /v1/openapi.json`.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `401` on every route | missing or wrong token |
| `429` | too many requests or too many wrong tokens |
| no work claimed | no chain configured, or no valid escrow for the job |
| no peers | the bootstrap node is unreachable, or your network blocks UDP (try a TCP address) |
| start refused: address does not pin the peer | a bootstrap address must end with `/p2p/<peer id>` |
