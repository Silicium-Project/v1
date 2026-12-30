# Ledger, encoding and storage

## Canonical encoding (`sil-codec`)

Everything signed or hashed is CBOR produced by one encoder; decoding accepts only that exact form,
checks the size before parsing and limits nesting to 32 levels. A signature cannot be replayed on
another encoding of the same content.

Signed bytes are `domain || 0x00 || message`. Domains (`sil/v1/event`, `sil/v1/job-spec`,
`sil/v1/settlement`, …) prevent a signature of one kind from being valid for another.

## Model

A job starts with a spec signed by its requester. Each author has one chain per job: a sequence
number and the hash of the previous event. Jobs are independent.

The requester signs a spec in one of two ways: over its text, or by signing the deposit transaction that opens its
escrow. In the second case the transaction is stored next to the spec and is the only signature the wallet gives; it
also proves the `JobPublished` event ([ADR 0018](../../adr/0018-single-signature.md)).

| Event | Author | Effect |
|---|---|---|
| `JobPublished` | requester | creates the job |
| `Claim` | any peer | offers to compute; carries a recent Solana slot that orders claims ([ADR 0009](../../adr/0009-clock-proof.md)) |
| `Renew`, `Release` | claimant | extends or drops the lease |
| `Submit` | claimant | result hash |
| `VerifyOffer` | any peer but the claimant | offers to verify |
| `Attest`, `AttestTolerance` | selected verifier | signed verdict |
| `Finalize`, `FinalizeTolerance` | any peer | certificate of approvals |
| `Cancel` | requester | cancels the job |
| `CanaryReveal` | requester | reveals a committed test fragment |

The state of a job is a pure function of the set of events and the current time: arrival order has no
effect. No node votes for another.

## Rules on reception

Signature, size, shape, known job, author allowed, then the chain: the next event is inserted; an
early one waits (bounded); the same sequence with other content is equivocation and the author is
ignored for that job. Quotas bound jobs, events and bytes per job and per author.

## Storage (`sil-ledger-store`)

Append-only segments, each record with a checksum. On start the node replays and re-verifies every
event. An incomplete end of the last segment is truncated; any other corruption stops the node and is
never repaired silently. There is no compaction yet.

The event format changed with [ADR 0014](../../adr/0014-ledger-migration.md); there is no
automatic migration.
