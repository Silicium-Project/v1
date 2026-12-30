# Node configuration

Defaults, then the TOML file, then `SIL_*` environment variables. The node refuses to start on an
unknown key or a dangerous setting, and names the field. The desktop application writes this file
itself before each start.

## General

| Key | Default | Meaning |
|---|---|---|
| `data_dir` | `data` | keys, ledger and content; restrict it to the node user |
| `workloads_disabled` | `[]` | workloads the owner turns off |

## `[network]`

| Key | Default | Meaning |
|---|---|---|
| `listen` | QUIC on UDP 4001, IPv4 and IPv6 | listening multiaddresses |
| `bootstrap` | `[]` | entry peers, each pinned with `/p2p/<id>`; also used as relays |
| `external_addresses` | `[]` | public addresses of this node, for a relay behind a fixed IP |
| `relay_server` | `false` | serve as public relay; only if directly reachable |
| `upnp` | `true` | ask the router to open the port |
| `enable_mdns` | `false` | local network discovery |
| `network_id` | `""` | empty for production; a name such as `dev` for a separate network |

## `[control]`

| Key | Default | Meaning |
|---|---|---|
| `bind` | `127.0.0.1` | address of the control API |
| `port` | `8750` | port |
| `token_file` | none | required when `bind` is not the loopback |

## `[limits]`

| Key | Default |
|---|---|
| `max_message_bytes` | 65536 |
| `max_peers` | 128 |
| `max_ledger_bytes` | 2 GiB |
| `max_content_bytes` | 20 GiB |

## `[log]`

`level` (`error` to `trace`, default `info`) and `json` (default `false`).

## `[trust]`

`requesters`: public keys (64 lowercase hex characters) whose ledgers feed the local worker
reputation. Empty means no local reputation.

## `[chain]` (optional)

| Key | Meaning |
|---|---|
| `rpc_url` | Solana RPC, `http://` or `https://` |
| `program_id` | escrow program, base58 |
| `payer_keypair` | JSON key file that pays the fees. Without it, settlements go to the relay |
| `relay_url` | settlement relay; it pays the fees |
| `payout_file` | file with the wallet that receives the earnings: its public key, 64 hexadecimal characters. Read before each transfer; missing or empty: the earnings stay on the key of the node |

## `[render]` (optional)

| Key | Default | Meaning |
|---|---|---|
| `engine` | | render engine. A `.wasm` file (recommended) is isolated by construction on every system |
| `wall_ms` | 600000 | maximum duration of one block |
| `isolation` | `strict` | for a native engine: `strict` refuses to run without full isolation (always the case on Windows), `best-effort` uses what exists, `off` is for development |

## `[telemetry]` (optional)

```toml
[telemetry]
api_url = "https://siliciumlabs.org"
interval_s = 60
```

Sends machine state (CPU, memory, roles, tasks), signed by the node key, to the API, which accepts it
for linked machines only.

## `[testnet]` (test networks only)

`free_work = true` lets a worker compute without checking an escrow: the work is not paid. Refused
when `[chain]` is present.

## Environment variables

`SIL_*` variables override the file: `SIL_DATA_DIR`, `SIL_CONTROL_*`, `SIL_LOG_*`. The list, with the
variables of every other component, is in [environment variables](environment-variables.md).
