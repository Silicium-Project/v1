# ADR 0020 — Fixed trust rules on the chain

**Status**: accepted (requested by the maintainer), implemented in `v1-network`, `v1-chain`, `v1-web` and `v1-desktop`.
Consensus change: the on-chain program and the nodes change together. Amends ADR 0010 and ADR 0013.

## Context

The program kept a part of each reward according to a probability of fraud `π`, computed with parameters learned from
the population of keys and stored in a configuration account. Reserves were given back only when somebody asked for it,
and a proven fault was permanent. The rules must be easy to predict: a person who shares a computer has to know what is
held, for how long, and what a fault costs.

## Decision

**The rules are constants of the program.** `WorkerConfig::IN_FORCE` in `sil-chain-core` is the only set of
parameters. The program reads no configuration account, and the instructions that updated them are refused. A
rule changes with a new version of the program, reviewed like any other code.

**A key starts at one half, and its own work lowers the part held.**

| Settlements | 0 | 10 | 20 | 40 | 60 |
|---|---|---|---|---|---|
| Part held | 50 % | 37 % | 26 % | 11 % | 5 % |

The part held never goes below 5 %. The same table applies to the work of a worker and of a verifier. Past work is not
forgotten.

**A reserve comes back at a known time**: after 10 days for a worker, and after 24 hours or 20 votes for a verifier.

**The node collects its own reserves.** Every 10 minutes it looks for the reserves that are due, finds the escrows on
the chain from the history of its account, and sends one transaction per role. It waits until 50,000 lamports are due,
so that the fee (5,000 lamports) stays small. The node signs and pays with its own key, and the funds can only go to that
key. To pay those fees, 20,000 lamports stay on the key above the minimum Solana asks for: a transfer to the wallet of
the owner leaves them, and the first settlement of a new key funds them.

**A fault costs what this job holds.** It takes the part held for the job in question, 70 % for the requester and 30 % for
the approvers. The key then starts again as a new one. The reserves of its other jobs are kept and released at their
date. A fault is counted once per fragment, and the number of faults stays readable on the chain.

**A canary informs, it does not punish.** The requester alone knows whether a committed value is right, so a reveal is
not a proof for a third party. `ProveCanary` is refused by the program. The commitment, the comparison on the website
and the reveal in the ledger stay.

## Consequences

- The program must be deployed again before the new rules apply. Until then, a node with the new version still works
  with the program in place: a release that is refused costs nothing and is tried again later.
- Accounts already open stay readable. Nothing has to be migrated.
- The configuration accounts on the chain are no longer read. The population counters are still updated: they are
  statistics.
- A canary that is revealed as wrong gives no refund.
- The instruction numbers do not change.

## Rejected

- **Repairing the learned parameters**: a result that depends on the keys present is hard to predict and to check.
- **A permanent exclusion after a fault**: it costs an honest operator more than the job in question.
- **A central service that releases the reserves**: the network must not depend on one machine.
