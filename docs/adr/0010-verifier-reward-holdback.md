# ADR 0010 — Withholding part of verifier rewards

**Amended by [ADR 0020](0020-fixed-trust-rules.md)**: fixed part held, and a fault costs what the job holds.

**Status**: implemented in `v1-network` (`sil-chain-core`, `sil-ledger`, `sil-node`) and `v1-chain` (Solana program), on
`dev` as of 2026-12-17. Consensus change: the program and all nodes change at the same time. The program on devnet was
last deployed on 2026-12-12 (11:15 UTC), after the last change to its sources (2026-12-10). See "State of the code" for what differs from the decision below.

## Context

One owner can control several keys. They can make these keys vote together as verifiers and validate their
own results. Today nothing costs a key that votes wrongly.

## Decision

A bond per verifier, taken from its earnings and not deposited in advance.

1. **Withheld share**: 50% of each vote's verifier reward is put in reserve on-chain, in the name of the key.
2. **Release**: the reserve of a vote is released at the first deadline reached among:
   - 20 settlements after the key's last vote;
   - 24 hours after the key's last vote.
3. **Penalty**: if a vote of the key is judged false (disagreement with the accepted result, ADR 0008), the
   key's reserve is confiscated, in whole or in part. The exact scale remains to be set.
4. **Selection**: the verifiers of a fragment are drawn unpredictably for the author of the result. The draw
   uses a value that nobody chooses alone (a Solana slot hash).
5. **Number of verifiers**: to be set. No value is chosen yet.

## Consequences

- An owner who multiplies keys must lock 50% of their verification earnings during the release period, and
  risks losing them.
- A new key has no bond to deposit: it accumulates one. The entry cost is low, but the first period of
  earnings is locked.
- **Format**: a new reserve account per key in the Solana program, new release and confiscation instructions.
  Incompatible deployment: all nodes change at the same time.
- An inactive key recovers its reserve at the 24-hour deadline.

## Former open points, as settled in the code

- **Settlements counted for the release**: the verifier's own votes only (see "Review fix" below).
- **Confiscation scale**: the penalty is capped by the verifier's whole reserve, but it takes only what the judged
  escrow holds for that verifier (`Escrow::consume_held`, fed with the account's `reserved` as the cap). It is split 70% to the requester and 30% equally among the
  approvers of the majority; the rounding remainder goes to the requester. A proven false verdict also sets the
  verifier's trust `π` to 1 for good (ADR 0013, M4 and D4).
- **Number of verifiers**: set per job (`verifications_required` in the job terms), odd and at most 15. Since
  ADR 0013 lot 3 the node computes the quorum when the job is created.

## State of the code (2026-12-17)

Rules checked against `v1-network` `fbb62a3`, the revision pinned by `dev`; the penalty path was also read in the
Solana program of `v1-chain` `745bbbb`.

- **Withheld share**: 50% of each verifier reward (`reserve::RESERVE_PERCENT`).
- **Probation (added after this decision)**: for a key's first 20 counted votes (`reserve::PROBATION_VOTES`) 100% of
  its reward stays in reserve. It uses the existing `votes` counter of the verifier account.
- **Release**: per reserve entry, at the first of 20 of the verifier's own votes after the booking
  (`RELEASE_AFTER_SETTLEMENTS`) or 24 hours (`RELEASE_AFTER_SECONDS`).
- **Draw**: results are ranked by `SHA-256("sil/verifier-draw/v1" || Submit id || key)`, smallest first, for offers
  issued within `DRAW_WINDOW_MS` (2 s) of the result (`sil_ledger::draw_rank`). After the window, nodes offer in the
  order of their verifier ticket (ADR 0013, D3), with a seed taken from a slot window.
- **Known limit, point 4 of the decision not met as written**: the draw seed is the `Submit` id, which the claimant
  fixes, not a Solana slot hash that nobody chooses alone. The claimant does not choose who offers inside the window.
  Using a slot hash in the ledger draw changes the event format and is not done.

## Review fix: per-job release and confiscation

- **Release**: the counter counts only the verifier's **own** votes, since its oldest pending reserve
  (`pending_since`). Anyone can no longer advance it by settling other jobs. The 24-hour deadline after the
  last vote stays in place.
- **Per job**: each `SettledFragment` carries `held` (the reserve of each approver on this fragment). A penalty
  consumes only what this escrow withheld for the verifier; a release (`ReleaseReserve`, with the escrows as
  accounts) only takes what these escrows hold. No more cross-job confiscation.
- The global statistics account is removed.
