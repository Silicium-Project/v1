# ADR 0018 — One signature to launch a job

**Status**: accepted (requested by the maintainer), implemented in `v1-network` and `v1-web`. Extends ADR 0007 and
ADR 0009; keeps the format they defined.

## Context

To launch a job from the website, the wallet was asked three times: the job specification (text), the deposit
(Solana transaction), and the publication event (text). Three windows for one intention is slow. It also teaches
people to approve without reading, and a refusal at the third window left a paid deposit without a job.

The deposit already says everything. Its `Open` instruction carries the identifier of the job, which is the hash of
the specification, and the terms of the escrow. Whoever signs it orders that job and no other.

## Decision

The signature of the deposit transaction is also the signature of the job.

- The specification gains one optional field, `published_at_ms`. It is covered by the job identifier.
- The signed specification gains one optional field, `deposit`: the message of the transaction, exactly as signed.
  Its `signature` is then the requester's signature over that message.
- A publication with a deposit is valid when all of this holds:
  1. the requester's signature over the message is valid;
  2. the message is a well-formed Solana message, legacy or version 0, with no byte left over;
  3. it contains an `Open` instruction for this job identifier, with the terms that the specification imposes, whose
     first account is the requester, among the signers;
  4. every other field of the event is the one the specification imposes: author, sequence 1, no previous event, date
     equal to `published_at_ms`, same signature.
- The identifier of such an event ignores the deposit and the signature.

The two older signatures stay valid: jobs already published can still be read, and a command-line client can keep
using them. The website only uses the deposit.

## Why each rule is there

| Rule | Without it |
|---|---|
| identifier of the job in the transaction | a deposit could be reused for another job |
| terms equal to the specification | the network would announce a price that the chain does not hold |
| requester among the signers of the instruction | someone who only signed next to the deposit would order a job |
| every field imposed | anyone could write a second version of the event, and have the requester excluded for signing two |
| identifier without the proof | a requester who signs again after an expired transaction would exclude itself, and nodes would disagree on the next event |
| unknown message versions refused | a format we do not know would be guessed |

The program address is not checked here, because this rule reads no chain. A transaction for another program can pass
it, but a node admits a job only when the escrow exists on the configured program with the same requester (ADR 0009),
and that program demands the requester's signature.

Nodes remember which messages they have verified by the hash of their bytes, not by the identifier of the event.
Otherwise a copy with a damaged proof would be relayed as already verified.

## Consequences

- One wallet window instead of three. The window shows the amount, not the text of the specification: the website
  shows the job, the price and the deposit before asking.
- **Every node must be updated before the website.** An older node cannot read the new field: it refuses the job, and
  lowers its opinion of the peer that sent it.
- The date is set before the wallet opens, so a publication can be older than a minute when it arrives. Publications
  were already exempt from the age limit when received from peers; they now are from the local API too.
- A node that has peers waits until it has caught up before it takes a job published more than ten seconds ago. A job
  therefore starts about two seconds later when the wallet takes its time.
- An event grows by the size of the message, at most 1,232 bytes.
- Cancelling still takes two signatures: the instruction on the chain, then the event that stops the network.

## Rejected

- **A temporary key in the browser**, allowed to sign for the wallet: whoever clears the browser's data loses the
  refund, and a stolen key spends.
- **No signature in the event, only a chain read**: every node would need the chain to check a message before
  relaying it, and an old ledger could not be checked again.

## Tests

`sil-ledger/src/tests/deposit.rs` covers each row of the table. `contracts/vectors/job-deposit.json` holds a real
transaction built by the website; both sides check it byte for byte.
