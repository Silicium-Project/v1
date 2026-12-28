# Use the account API

The API manages accounts and linked machines and lists your jobs. It is served by the website, under
`/v1`, over HTTPS. Jobs are signed on **your** side, never by the API.

## Sign in

**With a Solana wallet**: request a challenge with your base58 address, sign the message with the
wallet, send the signature to `POST /v1/auth/wallet/login`. The first valid signature creates the
account.

**With e-mail**: `POST /v1/auth/register`, then `POST /v1/auth/login` with `email` and `password`.

Both return a bearer token. Send it as `Authorization: Bearer <token>`. `POST /v1/auth/logout` ends
the session.

## Routes

| Route | Purpose |
|---|---|
| `GET /health` | service state |
| `GET /v1/network/status` | public network state |
| `GET /v1/network/terms` | the terms a job of a given workload and size must carry |
| `GET`, `DELETE /v1/account` | profile, deletion |
| `GET /v1/account/export` | your data |
| `PUT /v1/account/credentials` | set e-mail and password |
| `POST /v1/account/wallet/challenge`, `PUT /v1/account/wallet` | link a wallet: get the message, send its signature |
| `DELETE /v1/account/wallet` | unlink the wallet |
| `POST /v1/account/delete-challenge` | message to sign before deleting a wallet account |
| `POST /v1/devices/link-codes`, `GET /v1/devices`, `DELETE /v1/devices/{id}` | machines |
| `DELETE /v1/devices/{id}/purge` | delete a machine already revoked, for good |
| `PUT /v1/content` | upload an input |
| `POST /v1/jobs` | register a signed job: `job_id`, `event` (base64), `label` |
| `POST /v1/jobs/{id}/events` | send a signed event of your job (cancellation) |
| `GET /v1/jobs`, `GET /v1/jobs/{id}` | list and follow |
| `GET /v1/jobs/{id}/result`, `.../input` | result and input of your job |
| `GET /v1/jobs/{id}/settled` | on-chain settlement of your job |
| `PUT`, `GET /v1/jobs/{id}/origins` | where each passage of an embedding job comes from |

Routes for machines and nodes, not for a signed-in user. Each request carries its own proof:

| Route | Purpose |
|---|---|
| `GET /v1/devices/link-codes/{code}` | which account a link code belongs to |
| `POST /v1/devices/link`, `.../unlink`, `.../status`, `.../telemetry` | sent by a machine, signed with its key |
| `POST /v1/settlements` | relays a settlement signed by the approvers; the chain checks the signatures |
| `POST /v1/observability/batches` | signed reports of the nodes that chose to send them |
| `GET /v1/governance`, `.../access`, `.../stream`, `.../evidence` | governance pages, for the holders of an access ([ADR 0015](../adr/0015-node-observability-and-governance.md)) |

## Job states

| `state` | Meaning |
|---|---|
| `running` | the network is working on it |
| `finalized` | the result is final in the ledger. It does not say that a payment happened |
| `cancelled`, `expired` | ended without a result |
| `not_on_node` | the node the API uses does not know the job |
| `unknown` | the API could not reach the node; try again later |

## Errors

| HTTP | `code` | Meaning |
|---|---|---|
| 401 | `unauthenticated` | missing, wrong or expired token |
| 403 | `not_your_job` | the job is signed by another account's wallet |
| 409 | `job_taken` | another account already registered this job |
| 422 | `node_rejected`, `not_a_job` | the node refused the event |
| 429 | `rate_limited` | slow down |
| 503 | `node_unavailable` | the node did not answer; nothing was recorded |
