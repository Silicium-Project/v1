# Failure modes

What breaks, what the system does about it, what the user sees, and where to look. Every row was read
from the code of `v1-network`, `v1-api`, `v1-web` and `v1-desktop` at the revisions pinned in
`components.lock.json`; none of it is a promise beyond that code. Log lines are quoted as written: the
node logs in French. Logs go to the console (`tracing`); the desktop service appends the node output to
`node.log` in the data folder.

How the user is told:
- **Website**: an error code from the API, translated in `apps/web/src/i18n/en-errors.ts`.
- **Desktop app**: a stable code from the shell, translated in `apps/web/src/i18n/en-worker.ts`.
- **Node operator**: the log, and `GET` on the control API (status and job endpoints).

The resilience scenarios that replay some of these failures, with expected and observed results, will be
recorded separately once they have been replayed.

## 0. When a service we depend on is down

One line per dependency: what stops, what keeps working. The details are in the sections below.

| Dependency | Used by | When it is down | What keeps working | Section |
|---|---|---|---|---|
| Solana RPC | node, website | No new claim is accepted (claims are anchored on a recent slot); settlements wait in the outbox and are retried; deposits cannot be made on the website | Work already claimed is computed and verified; nothing is paid twice or lost | 4 |
| Settlement relay (`[chain] relay_url`) | node without a payer key | Settlements wait in the outbox, retried with a growing delay, `Rejected` after 5 failures | Computing and verifying | 4 |
| Other peers, bootstrap node | node | No job announcements, no claims, no verification by others; the node retries its bootstrap | The node keeps its ledger and catches up when peers come back | 3 |
| The node | API, desktop app | The API answers `node_unavailable` (503) and records nothing; the desktop service restarts the node | Accounts, sessions and the website pages that need no network data | 1, 6 |
| The API | website | Every action that needs an account or a job fails with `network` or `timeout` | Static pages of the website; the network keeps running without the API | 6 |
| Hugging Face (model download, first start only) | node | The embedding and classification workloads are not offered; the node logs why | Every other workload | 1 |
| Observability collector | node | Signed reports stay on disk and are sent again later (`observability batch pending; retrying from disk`) | Everything: reporting never blocks work | — |
| Update server (website `download/update/`) | desktop app | The update check fails with a network error | The installed version keeps running | — |
| Disk full or not writable | node | Events and the outbox cannot be saved; logged as `error` | The node keeps running; after a restart, what was not saved must come back from peers by catch-up | 2 |

## 1. The node process

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| The node program exits | The desktop service restarts it with a growing delay: 1 s, doubling, capped at 60 s. A run longer than 60 s resets the delay. | App: "The node is starting" while it comes back. | `nœud sorti` (with the exit status) |
| The node cannot be launched (file missing, refused) | Same restart loop; the reason is kept as the last exit. | `no_binary`: "The node program was not found…" or `start_failed`: "The node could not start. See node.log in the data folder." | `nœud non lancé`, `node.log` |
| The node log cannot be opened | The node still starts, without a log file. | Nothing. | `journal du nœud non ouvert` |
| The node service does not answer | The app reports it. | `daemon_unavailable`: close the app and start it again; if it persists, restart the PC. | — |
| Another program holds the service port | The app refuses to replace it. | `daemon_foreign`: close that program, start the app again. | — |
| The service comes from another app version and cannot be replaced | The app refuses to talk to it. | `daemon_outdated`: restart the PC. | — |
| The node is slow to start (first start) | The app keeps polling. | `unreachable`: "The node is starting. On first start, this can take several minutes." | — |
| The read token is wrong | Requests are refused. | `unauthorized`: "The node refused the read token." | — |
| A workload cannot run on this machine (missing model, runtime, isolation, failed preflight) | The node does not offer it; the others keep working. | The workload is absent from what the node offers. | `workload non offert : preflight en échec`, `pdf non offert…`, `embedding non offert…`, `classification non offerte…`, `rendu natif non offert : isolation indisponible`; `--preflight` lists each check |
| No chain configured | The node runs but claims nothing. | The node works for nobody. | `aucune chaîne configurée : les workers ne réclameront aucun fragment` |
| Test mode | Work without payment, on the test network only. | — | `mode testnet : travail sans paiement…` |

## 2. Disk

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| An accepted event cannot be appended to the ledger log | The error is logged and the node goes on with the next event. | Nothing at once. | `événement accepté mais non persisté` |
| The observation journal cannot be written | A gap appears in the event sequence. | Gap in the observation feed. | `observation not persisted; event sequence gap`, `cannot persist session marker` |
| The settlement outbox cannot be saved | The error is logged; the save is tried again when the outbox changes, and once more at shutdown. | Nothing at once. | `outbox non sauvegardée`, `outbox non sauvegardée à l'arrêt` |
| A probe result cannot be written | The probe is lost. | Nothing. | `sonde non écrite sur disque` |
| The desktop shell cannot read or write its data | It reports a storage error. | `storage` | — |

## 3. Network

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| A peer stops answering pings | The connection to it is closed. | One peer fewer. | `ping sans réponse : connexion fermée` |
| A peer fails while serving content | The next peer holding it is tried. When every peer has failed, the transfer ends with an "exhausted" error carrying the last failure. | A slower download, or a failed one. | `pair abandonné pour ce contenu` |
| The network event queue is full or closed | The event is dropped; catch-up brings it back later. | Nothing at once. | `file d'événements réseau pleine ou fermée : événement abandonné` |
| A listener reports an error | Logged. | — | `écoute interrompue` |
| IPv6 is not available | IPv6 is skipped, IPv4 is used. | Nothing. | `écoute IPv6 impossible : ignorée` |
| A content announcement fails | Logged. | — | `annonce de contenu impossible` |
| A catch-up round takes too long | The round is dropped and its slot is freed for the next round. | A node that joined late takes longer to be up to date. | `tour de rattrapage abandonné : trop long` |
| No known peer at all | The node logs it and tries again at its next bootstrap round (every 5 minutes on the dev server). | An empty peer list. | `Failed to trigger bootstrap: No known peers` |

## 4. Chain and payment

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| The Solana RPC cannot be read | The slot reader retries with a delay that starts at 2 s, doubles and is capped at 60 s. The chain only counts as answering if a read succeeded in the last 30 s. A node that cannot read a recent slot accepts no claim (claims are anchored on a signed slot). | New claims are refused while the RPC is down. A control API request that needs the chain returns `503` (`service indisponible`). | control API error text |
| A settlement is not sent, is rejected or is not confirmed in time | The outbox keeps it and retries with a growing delay (1 s, up to 60 s). After 5 failed submissions it becomes `Rejected`. After 120 s without any answer from the chain its status shows `Unknown`. | The settlement status in the node: pending, then confirmed, rejected or unknown. | `règlement refusé : non envoyé, rejeté, ou non confirmé à temps`; `règlement confirmé` |
| A fragment is already settled | The request is refused, nothing is paid twice. | `400` from the control API: `fragment déjà réglé`. | — |
| The escrow of the job cannot be found | The request is refused. | `404` from the control API. | — |

## 5. Computing and verification

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| A fragment fails on the worker | The worker releases the fragment, which reopens for another worker. | The job takes longer; no result is submitted for that attempt. | `fragment abandonné` (reason, fragment, attempt) |
| The worker lost its claim while computing (lease expired, claim superseded) | The result is thrown away: no submission, no double settlement. | Status `LeaseExpired`: "lease expired, to be taken again". | observation event `execution_superseded` |
| A verifier cannot verify | It waits 5 s and tries again; nothing is attested for that attempt. | Verification takes longer. | `vérification non menée`; event `verification_failed` |
| A verifier cannot publish its verdict | It waits 5 s and tries again. | Same. | `attestation non publiée` |
| A job reaches its deadline | Its status becomes expired. | "The job expired without a result." / "The computation was cancelled or expired. You can try again." | job status |
| Subscribing to the gossip topic of a job shard fails | Logged. The shard is already marked as subscribed, so this call does not try again. | Possibly fewer job announcements for that shard. | `abonnement au fragment de jobs impossible` |

## 6. API and website

| Failure | What the system does | What the user sees | Where to look |
|---|---|---|---|
| The node does not answer the API | The request fails without recording anything. | `node_unavailable` (503): "The node is unreachable. Nothing was recorded: try again later." | API log |
| The node rejects the request | The API relays the rejection. | `node_rejected` (422): "The node refused the request." | — |
| The network quorum cannot be reached | The network summary is not served. | `network_unavailable` (503). | API log |
| Invalid input | Refused before any work. | `invalid_input` (400): "Some information is invalid." | — |
| Too many requests | Refused. | `rate_limited` (429): "Too many attempts. Wait before trying again." and `quota_exceeded` | — |
| Body too large | Refused. | `too_large` (413): "The file or request is too large." | — |
| Session expired | Refused. | `unauthenticated` (401): "Your session has expired. Sign in again." | — |
| Unexpected API error | Refused. | `internal` (500): "Internal service error. Try again later." | API log |
| The browser has no connection | The request never leaves. | `network`: "Cannot connect. Check your network connection." | browser console |
| The API is slow | The browser gives up. | `timeout`: "The server took too long to answer. Try again." | — |
| The wallet or the on-chain read fails | The action is not done. | "The on-chain settlements could not be read." / "The proof could not be sent." | browser console |

## 7. What is not covered here

- Failures of the hosting provider, of the DNS or of the TLS certificate of the website.
- Loss of the node seed: it cannot be recovered. Back up `node.seed`.
- Behaviour under attack (flooding, forged events): see `docs/technical/protocol/` and the security
  documentation.
- Verifiers that are too few or that disagree: the quorum rule is in `protocol/verification.md`; the
  resulting job states are not listed here because they were not replayed.
- Reproduction with measured figures: this page lists the designed reaction. The scenarios that replay a
  node stop, a late arrival or an RPC outage, with expected and observed results, are separate records.
