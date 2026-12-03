# ADR 0010 — Withholding part of verifier rewards

**Status**: implemented. Rules in `v1-network` (`sil-chain-core`, `sil-ledger`, `sil-node`), Solana program in
`v1-chain`. Program upgraded on devnet on 2026-12-02 (`5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx`,
slot 528803366). Consensus change: the program and all nodes change at the same time.

## Context

One owner can control several keys. They can make these keys vote together as verifiers and validate their
own results. Before this ADR nothing cost a key that voted wrongly, and the first keys to offer took the
verifier places.

## Decision

A bond per verifier, taken from its earnings and not deposited in advance, plus a draw of the verifiers.

1. **Withheld share**: 50% of each vote's verifier reward is put in reserve on-chain, in the name of the key
   (`reserve::RESERVE_PERCENT`).
2. **Probation of new keys**: for its first 20 counted votes (`reserve::PROBATION_VOTES`), 100% of a key's
   verifier reward stays in reserve. It is then released and confiscated like the rest of the reserve. The
   existing `votes` counter of the verifier account is used: no new account field.
3. **Release**: each reserve entry is released at the first deadline reached among:
   - 20 of the verifier's **own** votes after the booking (`RELEASE_AFTER_SETTLEMENTS`);
   - 24 hours after the booking (`RELEASE_AFTER_SECONDS`).
4. **Penalty**: when a vote of the key is judged false (disagreement with the accepted result, ADR 0008), the
   reserve that this escrow withheld for the key is confiscated. 30% goes to the majority approvers
   (`MAJORITY_SHARE_PERCENT`), the rest to the requester.
5. **Selection (draw)**: offers issued at most 2 s after the result (`DRAW_WINDOW_MS`) are ranked by
   `SHA-256("sil/verifier-draw/v1" || Submit id || key)`, smallest first, instead of by time. Later offers
   come after them in time order (replacement of a silent verifier). `Finalize` accepts only approvers
   chosen by this draw. Nodes offer without rank delay during the window and verify only once it closes.
6. **Number of verifiers**: set per job (`verifications_required` in the job terms).

## Consequences

- An owner who multiplies keys must lock 50% of their verification earnings during the release period, and
  risks losing them. A new key locks 100% for its first 20 votes.
- Being the fastest or the closest to the claimant no longer wins a verifier place.
- An inactive key recovers its reserve at the 24-hour deadline.
- Verification starts about 2 s later (draw window).

## Known limits

- **The draw seed is chosen by the claimant.** The `Submit` id depends on the claimant, who can grind results
  to favour their own keys. Point 4 of the original decision (a Solana slot hash nobody chooses alone) is
  not done yet: it changes the event format.
- **Backdated offers.** An offer that claims a time inside the window but arrives late can still change the
  draw and undo a finalization, as long as nodes accept it live (about one minute, `too_old_for_live`).
- **The program does not know the draw.** A settlement signed directly on-chain by several keys of one
  owner is not blocked by the program; the reserve (100% for new keys) and the requester penalty are what
  make it costly.

## Review fix: per-job release and confiscation

- **Release**: the counter counts only the verifier's **own** votes, since its oldest pending reserve
  (`pending_since`). Anyone can no longer advance it by settling other jobs. The 24-hour deadline stays.
- **Per job**: each `SettledFragment` carries `held` (the reserve of each approver on this fragment). A penalty
  consumes only what this escrow withheld for the verifier; a release (`ReleaseReserve`, with the escrows as
  accounts) only takes what these escrows hold. No more cross-job confiscation.
- The global statistics account is removed.
