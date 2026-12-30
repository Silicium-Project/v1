# Verification

A result is never taken on trust. `verifications_required` selected verifiers, other than the
claimant, must approve it. A claimant never verifies its own result.

## Quorum

The quorum is odd ([ADR 0005](../../adr/0005-verifier-quorum.md),
[ADR 0012](../../adr/0012-quorum-and-bond-sharing.md)). The API sets it at submission from the
verifiers online: up to 3, and 1 when fewer than four verifier nodes are available, since the
requester is not counted. The protocol maximum is 15.

## How a verifier judges

Each workload declares how it is checked: recompute everything, or recompute a sample of blocks.
Embeddings are compared within a tolerance, because floating-point inference is not bit-for-bit
reproducible across machines.

The sample seed is derived from the verifier's own signature over the task and the result: the
verifier cannot redraw it, anyone can check it, and the worker cannot predict it.

## What sampling does not prove

It is a statistical deterrent, not a proof of computation. A single falsified block among many is
likely to go unnoticed by one verifier. An approved result is "not contradicted", not proven exact.

## Canaries

A requester can commit to known results in the job spec and reveal them later in the ledger. A wrong
result tells the requester not to trust the job. It is not a proof on the chain: it takes no reserve and
gives no refund.
