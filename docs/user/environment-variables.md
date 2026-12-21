# Environment variables

Every variable read by the components, from the code on `dev` (2026-12-21). A variable that is not on this page
is not read. "Build" means the value is read when the program is compiled, not when it runs.

## Node (`network`, `chain/node`)

The node reads its TOML file first ([configuration](configuration.md)); these variables override it.

| Variable | Overrides | Example |
|---|---|---|
| `SIL_DATA_DIR` | `data_dir` | `/var/lib/silicium` |
| `SIL_CONTROL_BIND` | `[control] bind` | `127.0.0.1` |
| `SIL_CONTROL_PORT` | `[control] port` | `8750` |
| `SIL_CONTROL_TOKEN_FILE` | `[control] token_file` | `/etc/silicium/control.token` |
| `SIL_LOG_LEVEL` | `[log] level` (`error`, `warn`, `info`, `debug`, `trace`) | `debug` |
| `SIL_LOG_JSON` | `[log] json` | `true` |

A wrong value stops the node at start, with the name of the variable.

| Variable | When | Meaning |
|---|---|---|
| `SIL_OBSERVABILITY_URL` | run | where signed observability reports are sent ([ADR 0015](../adr/0015-node-observability-and-governance.md)) |
| `SIL_APP_VERSION` | run | version reported in telemetry; set by the systemd unit and the desktop app. Default: the crate version |
| `SIL_DISTRIBUTION_COMMIT` | run or build | commit of the `v1` distribution that shipped this binary; also read from a file next to the binary |
| `SIL_BUILD_COMMIT` | build | commit of the node source, shown in observability reports |
| `SIL_SANDBOX_LAUNCHER` | run | path of `sil-sandbox-launch`, the isolation launcher of native render engines. Default: next to the node binary |
| `SIL_AGENTS_MODELS` | run | comma-separated models offered by the `ia/agents` workload; must include the default model |

## API (`services/api`)

The API reads only environment variables. It refuses to start when one is wrong, and lists every problem.

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `SIL_API_NODE_URL` | yes | | control API of the node, `http://` or `https://` |
| `SIL_API_NODE_TOKEN_FILE` | yes | | node token file; one line must carry the scopes `read` and `submit` |
| `SIL_API_ADDR` | | `127.0.0.1:8080` | listening address |
| `SIL_API_STORE` | | `data/silicium.db` | SQLite database |
| `SIL_API_WEB_DIR` | | none (API only) | built website to serve |
| `SIL_API_ALLOW_REGISTRATION` | | `true` | allow new e-mail accounts |
| `SIL_API_SESSION_HOURS` | | `24` | session lifetime, 1 to 720 hours |
| `SIL_API_PAYMENTS` | | `false` | jobs are settled on the chain |
| `SIL_API_CONNECT_SRC` | | none | extra origins the website may call (the Solana RPC), comma separated |
| `SIL_API_CORS_ORIGINS` | | none | origins allowed to call the API (the desktop app), comma separated |
| `SIL_API_LOG_JSON` | | `false` | JSON logs |
| `SIL_API_NETWORK_ID` | | empty | network name; `dev` for the development network |
| `SIL_API_GOVERNANCE_ACCESS` | | `token` | `token`, or `dev_vpn` (only with `SIL_API_NETWORK_ID=dev`) |
| `SIL_API_GOVERNANCE_TOKEN` or `SIL_API_GOVERNANCE_TOKEN_SHA256` | | none | access to the governance pages, as the token or its SHA-256 |
| `SIL_API_GOVERNANCE_STORE` | | none | database of the governance collector |
| `NOTIFY_SOCKET` | | set by systemd | watchdog notifications |

## Website (`apps/web`), at build time

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_BASE` | empty: same origin | API address; set for the desktop app build (`.env.desktop`) |
| `VITE_SIL_ENV` | `prod` (or `dev` on the dev host) | `dev` shows the development downloads and links |
| `VITE_DESKTOP_SCHEME` | `silicium` | link scheme that opens the desktop app (`silicium-dev` for dev) |
| `VITE_SOLANA_RPC` | Solana devnet | RPC used for deposits |
| `VITE_ESCROW_PROGRAM` | the devnet program | escrow program id |
| `SIL_ENV` or `SIL_RELEASE_CHANNEL` | `prod` | which installers and node bundles the build scripts copy (`dev` or `prod`) |

## Desktop app (`apps/desktop`), at build time

| Variable | Default | Meaning |
|---|---|---|
| `SIL_ENV` | production | `dev` builds the development app (other data folder, other node identity, dev network) |
| `SIL_RELEASE_CHANNEL` | `prod` | update channel the app follows (`dev` or `prod`) |
| `SIL_DEV_SOLANA_RPC`, `SIL_DEV_ESCROW_PROGRAM` | devnet values | chain used by the dev build |
| `SIL_PROD_SOLANA_RPC`, `SIL_PROD_ESCROW_PROGRAM` | devnet values | chain used by the production build |

At run time, `SIL_NODE_BIN` points the app to another node binary (development only).

## Tests only

| Variable | Component | Meaning |
|---|---|---|
| `SIL_EMBED_RUNTIME`, `SIL_EMBED_MODEL`, `SIL_EMBED_TOKENIZER` | `network` | files for the embedding tests |
| `SIL_CLASSIFY_RUNTIME`, `SIL_CLASSIFY_MODEL` | `network` | files for the classification tests |
| `SIL_REGENERATE_VECTORS` | `network` | rewrite the shared test vectors instead of checking them |
| `SIL_GOVERNANCE_E2E_URL` | `network` | local collector for the governance end-to-end tests (`#[ignore]`) |
| `SIL_RPC_URL`, `SIL_ESCROW_PROGRAM`, `SIL_PAYER_KEYPAIR` | `chain/adapter` | devnet tests (`--ignored`); they spend a few hundredths of devnet SOL |

## Scripts of this repository

| Variable | Script | Meaning |
|---|---|---|
| `SIL_ENV` | `infra/vps/deploy.sh`, `infra/release/*` | `prod` or `dev` |
| `SIL_SSH_KEY`, `SIL_SSH_KNOWN_HOSTS` | `infra/vps/*`, `infra/release/*` | SSH key and known hosts for the server |
| `SIL_BACKUP_RECIPIENT` | `infra/vps/backup.sh` | GPG fingerprint the backups are encrypted to |
| `SIL_DOMAIN`, `SIL_BUILD_DIR` | `infra/` | domain and build folder of the deployment scripts |
| `SIL_LAB_*` | `infra/podman/` | access to the network lab ([governance and lab](../operations/governance-live-paths.md)) |

Secrets (keys, tokens, passwords) are never set in a committed file: CI stores them as environment secrets,
and a workstation keeps them out of the repository.
