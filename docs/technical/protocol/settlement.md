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
| `Cancel` | requester | cancel the job; five minutes later `Refund` opens to anyone, and always pays the requester |
| `RegisterVerifier`, `RegisterWorker` | anyone | create the on-chain account of a key |
| `ReleaseReserve`, `ReleaseWorkerReserve` | anyone | pay a held reserve to its owner when due |
| `Penalize` | anyone | penalise a verifier that voted against the majority, with its signature as proof |
| `ProveWorkerFault` | anyone | a signed result contradicting the settled one: what this job holds for the worker is seized |
| `ProveCanary`, `UpdateWorkerConfig`, `UpdateVerifierConfig` | nobody | refused since [ADR 0020](../../adr/0020-fixed-trust-rules.md); the numbers stay reserved |

A fragment is settled at most once. A closed escrow cannot be reopened for the same job.

## Fees and reserves

- A fixed settlement fee of 10 000 lamports per fragment goes to whoever submits the transaction; the
  requester funds it in the deposit.
- Part of each reward is held in reserve: half for a new key, 37 % after 10 settlements, 26 % after 20,
  and 5 % from 60 on. The program computes it alone, from the account of the key.
- A verifier reserve is due after 20 votes or 24 hours, a worker reserve after 10 days. The node of
  the owner claims it on its own, every 10 minutes, once the amount is worth the fee.
- A proven fault takes what the job in question holds, and the key starts again as a new one
  ([ADR 0020](../../adr/0020-fixed-trust-rules.md)).

## Submission

The node keeps an outbox: it reads the escrow before each send, retries with backoff, treats
"already settled as intended" as success, saves atomically and refuses a corrupt file. A node without
a payer key sends its settlements to a relay.

## Status

Devnet only.
