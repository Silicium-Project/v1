# Guarantees

What the network guarantees to a requester and a worker.

Status: Solana **devnet**. No real value is at stake.

## 1. Execution and payment

The network does not execute a task exactly once. It executes it **at least once** and pays it
**once**.

- **Execution.** A claimed fragment whose lease expires goes back into play, so two machines can
  compute it. The ledger keeps one result.
- **Events.** Every event is identified by its hash. A duplicate is ignored.
- **Payment.** The on-chain program settles a fragment once. A second settlement of the same
  fragment is refused by the escrow state.

## 2. What is authoritative

- **Money:** the Solana chain. A worker is paid only by a settlement signed by the verifiers of the
  fragment. An earning shown before that is not acquired.
- **Task ledger:** each node rebuilds it from signed events. During a network partition two sides
  can see different states; the chain decides payment.

## 3. Before you approve a deposit

Check in your wallet that:

1. the program is `5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx` (Solana devnet);
2. the amount matches the deposit shown on the page, plus account rent and fees;
3. the wallet preview shows no transfer to any other address.

## 4. Escrow rules

- The requester opens the escrow before the job is published; without it no worker claims the job.
- The remaining balance can be refunded to the requester after the job deadline plus 24 hours. The account rent
  stays locked, so that the same job can never be opened again.
- A verifier or worker without an on-chain account is not paid. A proven fault takes what the job holds for it, and
  the key starts again as a new one ([ADR 0020](../adr/0020-fixed-trust-rules.md)).
- Part of each reward is held in reserve and released later, so that misbehaviour can be penalised
  ([ADR 0010](../adr/0010-verifier-reward-holdback.md),
  [ADR 0012](../adr/0012-quorum-and-bond-sharing.md),
  [ADR 0013](../adr/0013-multidimensional-bayesian-reputation.md)).

## 5. Verification

Selected verifiers, other than the claimant, must approve a result before it is paid. Their number
is odd and follows the verifiers online ([ADR 0005](../adr/0005-verifier-quorum.md),
[ADR 0012](../adr/0012-quorum-and-bond-sharing.md)).

## 6. Privacy

Job inputs, results and ledger events travel on a peer-to-peer network and are stored by the nodes
that take part. **Do not submit private or personal data.** Deleting your account removes it from the
API; it cannot erase what other nodes already received.

## 7. Isolation of computation

Users do not submit code. Workloads are a fixed list
([contracts/workloads](../../contracts/workloads/)).
