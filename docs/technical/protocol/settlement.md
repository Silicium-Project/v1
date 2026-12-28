# Settlement

The ledger decides who did what; the chain pays once, on the approvers' signatures. The program does
not replay the computation or read the ledger.

Program (devnet): `5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx`. Rules live in `sil-chain-core`; the
program in `v1-chain` is a shell around them.

## Instructions

| Instruction | Who | Effect |
|---|---|---|
| `Open`, `TopUp` | requester | create and fund the escrow of a job |
| `Settle` | any fee payer | pay one fragment; approver signatures are Ed25519 precompile instructions of the same transaction |
| `Refund` | requester | after the deadline plus 24 h, return the unpaid balance and close |
| `Cancel` | requester | cancel the job; five minutes later `Refund` opens to anyone, and always pays the requester (in the code, not yet deployed on devnet) |
| `RegisterVerifier`, `RegisterWorker` | anyone | create the on-chain account of a key |
| `ReleaseReserve`, `ReleaseWorkerReserve` | anyone | pay a held reserve to its owner when due |
| `Penalize` | anyone | penalise a verifier that voted against the majority, with its signature as proof |
| `ProveWorkerFault` | anyone | a signed result contradicting the settled one: the worker reserve is seized |
| `ProveCanary` | requester | reveal a canary: accused reserves go to the requester |
| `UpdateWorkerConfig`, `UpdateVerifierConfig` | anyone | advance the epoch configuration computed on chain |

A fragment is settled at most once. A closed escrow cannot be reopened for the same job.

## Fees and reserves

- A fixed settlement fee of 10 000 lamports per fragment goes to whoever submits the transaction; the
  requester funds it in the deposit.
- Half of a verifier reward is held in reserve and released after 20 settlements or 24 hours. Part of
  a worker reward is held according to its score.
- A new verifier or worker is on probation; a proven fault excludes it from payment.

## Submission

The node keeps an outbox: it reads the escrow before each send, retries with backoff, treats
"already settled as intended" as success, saves atomically and refuses a corrupt file. A node without
a payer key sends its settlements to a relay.

## Status

Devnet only.
