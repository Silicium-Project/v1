# ADR 0013 — Reputation: an economic security core, then a performance layer

**Status**: proposed. This is a rewrite of the first version of ADR 0013 ("Multi-dimensional Bayesian reputation and
probabilistic claim assignment"). It keeps what that version already delivered (phase 1: the deterministic primitives
of `sil-bayes`; phase 2: the resource vector of `sil-workload-spec::Resources`) and reorders the rest: security first,
performance after.

ADR 0006, 0008, 0010 and 0012 stay in force. This ADR extends them (a worker account, a reserve for workers, a weighted
draw); each extension is listed in the rollout and none changes them before its own lot.

The numerical values in this text are **starting points**, to be set by the simulation described in § "Validation".
They are not decisions.

## Context

What the network has on `dev` today:

- A local score per worker and per verifier (`sil-reputation`): `(good + 1) / (good + bad + 2)`, success weight 1 to 2
  by value, half-life 7 days. It counts only observations from `trusted_requesters` (`[trust] requesters` in the node
  configuration), and it caps `max_parallel` (at most 8 tasks, with a floor of 4 in the node).
- A derived score read from the ledger (`derived_reputation`): same rule, deterministic, display only.
- An on-chain verifier score (ADR 0006): start 5 000, +100 per approved settlement, −1 000 per penalty, eligible from
  2 500.
- A reserve on verifier rewards (ADR 0010): 50 % withheld, released after 20 own votes or 24 h; confiscated on a proven
  contrary verdict (ADR 0012), 70 % to the requester and 30 % to the majority.
- Claims ordered by `(anchor_slot, issued_at_ms, id)` (ADR 0009); verifiers drawn from a Solana slot hash (ADR 0010).

Problems this leaves, in order of seriousness:

1. **A fresh key looks better than a mediocre honest one.** An unknown key scores 0.5; a machine with a genuinely mixed
   record scores below it. Abandoning a bad identity is free (whitewashing).
2. **One key, one chance.** The verifier draw does not weigh what is at risk. An owner of ten keys without any bond
   holds ten times the seats of an honest owner of one key. The first version of this ADR acknowledged the same limit
   for claims.
3. **Evidence is not weighted by cost.** An observation counts if its requester is in a configured list, whatever the
   value actually settled. Colluding parties can exchange small jobs to build a record.
4. **No ground truth for verifiers.** A verifier is "right" when it agrees with the outcome. A colluding majority
   validates itself.
5. **No audit floor.** Nothing keeps verifying a machine whose record is excellent, so a long honest record can be
   spent on one large fraud.
6. **Workers have no on-chain standing.** Only verifiers have an account; a worker's record is each node's opinion.
7. **The local score does not work today.** The governance reports of the `dev` network on 2026-12-09 show
   `trusted_requesters: []` on the three active nodes: every score stays at 0.5 and `max_parallel` never grows.

## Principles

1. **Reputation is not the security.** Security comes from value at risk, verification and proof of fault. Reputation
   only lowers the cost of verifying machines that have earned it, and it never removes verification entirely.
2. **Cheap to lose, slow to gain.** A bad outcome weighs more than a good one and fades more slowly. A proven fault is
   permanent.
3. **Evidence has a price.** What counts is what moved money on-chain, so faking it costs fees and locked reserve.
4. **Bound the damage per identity, not per person.** Nobody can tell that two keys have one owner. The rules must
   hold when they have.
5. **Deterministic where it governs.** Any value used to allocate work or money is computed from signed events and
   on-chain state with integer fixed-point arithmetic (`sil-bayes`). Floating point is for display only.
6. **Measured, never declared.** No self-declared value (announced VRAM, announced disk) enters a score until a
   measurement corroborates it.

## Threat model

| Attack | Goal | Answered by |
|---|---|---|
| Disposable keys (Sybil) | many seats or many free claims | A1, A5 |
| Whitewashing | shed a bad record | A4 |
| Colluding worker and verifiers | validate a false result | A5, A6 |
| Lazy verifier (rubber stamp) | collect rewards without checking | A6 (canaries) |
| Wash trading | build a record with self-dealing | A3 |
| Farm then exploit | spend a long record on one fraud | A1, A6 (audit floor) |
| False penalty by a requester | harm an honest verifier | proof-based penalty (ADR 0012, unchanged) |

Out of scope: an attacker who holds real capital and behaves honestly for long enough. The defence is only that this
costs more than the fraud can return (see the inequality in A6).

# Part A — Security core (done first)

## A1. Value at risk per identity

Each identity has a **limit on the value it may hold in open work**:

```
limit(id) = L0 + κ · ( bond(id) + τ · earned(id) )
```

- `L0` is a small constant: a new identity can work, on small jobs only (the probation).
- `bond(id)` is the reserve held in its name (A2), plus an optional deposit.
- `earned(id)` is the standing value built from settled work (A3, A4).
- A node refuses to claim above the limit of the claimant it sees. This is a node policy computed from the signed
  ledger and the last confirmed on-chain standing; it is not a consensus rule, because the ledger does not read
  Solana state (ADR 0006). **The hard guarantee is the settlement-time reserve and slash**, which the program enforces.

This replaces "number of tasks" with "value at risk" as the quota. A fleet of disposable keys then shares a small
bound per key instead of multiplying parallelism. It does not stop a fleet from existing; it bounds what each key can
lose or steal, and this is the stated principle 4.

## A2. On-chain account and reserve for workers

Same shape as `VerifierAccount`: `standing`, `reserved`, `settled value`, `faults` (the layout is to be fixed with the
program; the verifier account is 24 bytes today).

- The share withheld from a worker's reward follows its standing: from `R_new` (for example 50 %, as for verifiers)
  down to `R_min` (for example 10 %) as the standing grows. A new worker therefore builds its bond out of its own
  earnings, with no deposit.
- A proven fault confiscates the reserve (the ADR 0012 mechanism, 70/30 unchanged).
- A worker whose standing falls under a threshold is not paid; same rule as `IneligibleVerifier`.

## A3. Evidence weighted by value, with saturation per pair

- Only a **settled fragment** is evidence: it moved money on-chain. The list `trusted_requesters` stops being a
  precondition. Any requester can produce evidence, and producing it costs the fees and the escrow.
- Weight of one settlement: `w = min(w_max, 1 + log10(1 + value))` (as today, with a cap).
- **Saturation per pair** (requester, subject): the total counted for one pair is
  `C · (1 − e^(−Σw / C))`, computed with a fixed table. Repeating the same exchange stops paying after `C`.
  Self-dealing and rings of two parties therefore build a bounded record.
- The set of requesters that vouch for a subject is available to the offline analysis (an alert for rings), but it is
  not a rule.

## A4. A conservative score

- Rank and gate on a **low quantile** (for example 20 %) of a Beta distribution, not on its mean.
- Pessimistic prior (for example Beta(1, 3)): an unknown identity ranks below a record that is genuinely mixed.
- Asymmetry: a failure counts `λ` times a success (start at `λ = 4`).
- Two half-lives: successes fade over about 14 days, failures over about 30 days. An identity must keep working to keep
  its rank, and a bad period is forgotten more slowly than a good one.
- A proven fault (signed contrary verdict, ADR 0012) is counted on-chain and does not fade by itself.

## A5. Verifier draw weighted by bond

The draw keeps its source (a slot hash posterior to the result, ADR 0010) and gains a weight:

```
weight(id) = min(bond(id), B_cap) · standing(id)^γ
```

- The cap `B_cap` prevents the largest holder from taking every seat.
- **A shared probation lane**: at most a fixed share `p_probation` of the seats of each fragment is open to identities
  with no bond, and that share is split among all of them. A fleet of keys with no bond shares one lane; it does not
  multiply it. (The first version gave every agent its own floor, which a fleet multiplies.)
- Quorum size follows the standing (A6). The number of verifiers per fragment, still open in ADR 0010, is set here.

## A6. Audit floor and canaries

- **Audit floor.** Verification intensity may fall with standing, but never under `k_min` verifiers, and a random share
  `p_min` of fragments (start 10 %, drawn from the same slot hash) always receives the full quorum, whoever the worker
  is. The aim is that cheating is never worth it:

  ```
  gain_of_cheating  <  p_audit · ( slash + discounted_future_earnings )
  ```

  `p_min` and the bond are set so that this holds for the modeled attackers.
- **Canaries.** Fragments whose result is known and which a verifier cannot tell from real ones. A verifier that
  approves a known-bad result loses its reserve (the ADR 0012 mechanism); one that rejects a known-good result loses
  a small step of standing. Canaries give the ground truth that agreement with a majority cannot give.
  The escrow holds a commitment (hash of the expected result) opened at settlement. Who funds and injects them is an
  open point.

## A7. Where the numbers come from

All Part A values (`L0`, `κ`, `τ`, `R_new`, `R_min`, `C`, `λ`, half-lives, `B_cap`, `γ`, `p_probation`, `p_min`,
`k_min`) are set by simulation before any format change (see Validation).

# Part B — Performance layer (later)

This is the content of the first version of this ADR, kept and reduced. It answers "who is good at what", and it reads
Part A's standing as a gate: **a Part B score never lifts a limit set by A1 and never touches money.**

- **B1. Measured dimensions**, starting with three scalars (reliability, verification accuracy, timeliness), then
  network speed, computation speed, storage retention, model inference and GPU/RAM capability. Rates use
  Beta-Bernoulli; continuous measurements use Normal-Gamma. All transcendental functions go through fixed
  tables in integer arithmetic (`sil-bayes`, phase 1, done).
- **B2. Measurement sources.** A real job's result with a duration anchored on-chain (a Solana slot, ADR 0009), or a
  probe with a known answer launched by a peer and signed as a ledger event.
- **B3. Specialization by resource vector** (formerly § 3 of this ADR; the comments in `tools/workloads/` that cite
  "ADR 0013 § 3" refer to this). The vector `compute`, `memory`, `network`, `storage` (0 to 100) comes from the static
  descriptor of the workload (`sil-workload-spec::Resources`, phase 2, done). Scoring reads the vector, never the
  workload name.
- **B4. Power-to-result diagrams** per dimension, learned from verified measurements, to detect a gap between announced
  power and result. A signal for the score; never a reason to reject a result.
- **B5. Dynamic thresholds** by network state, deterministic, clamped and smoothed.
- **B6. Claim assignment.** Independent draw per claim, `hash(slot_seed ‖ claim_id) < p(score)`, with `p` growing with
  the waiting time of the fragment so that no fragment blocks. The floor for the smallest agent comes from the shared
  probation lane (A5), not from a per-key chance.
- **B7. Exploration** of a new agent's specialization with a Thompson-style bandit, inside the value limit of A1.

# Validation

A simulation comes first, as a test harness in the repository on the deterministic crates. It models:

- a Sybil farm (many keys, no bond);
- a collusion ring (worker and verifiers with one owner);
- a lazy verifier (rubber stamp);
- whitewashing (restart after a bad record);
- wash trading between two parties;
- farm-then-exploit.

Acceptance criteria, for the chosen parameters:

1. For every modeled attacker, the expected net gain is zero or negative, including its fees and locked reserve.
2. An honest worker with no deposit reaches its full limit after a bounded, stated number of settled jobs.
3. The share of fragments fully verified stays above `p_min` and the total verification cost stays within a stated
   multiple of today's.
4. Two nodes with the same ledger and the same chain snapshot compute the same values, bit for bit.

# Rollout

Each lot that changes a signed or on-chain format is an incompatible deployment (as ADR 0009, 0010 and 0012): all nodes
move together, and existing ledgers are set aside by the established mechanism. The lots are grouped to keep that to
a minimum.

0. **No format change.** Make the existing local score work: configure the requesters of the `dev` network, or source
   evidence from settlements (A3). Apply the pessimistic prior, the asymmetry and the two half-lives (A4) to the local
   score. Build the simulation.
1. **One incompatible deployment:** worker account and worker reserve (A2), value-weighted evidence with saturation
   (A3), value limit (A1).
2. **One incompatible deployment:** weighted draw with a shared probation lane, quorum size by standing, audit floor
   (A5, A6).
3. **Canaries** (A6), once the injector and the funding are decided.
4. **Part B**, in the order B1, B2, B3 (done), then B4 to B7, driven by measured need (heterogeneous GPU or inference
   machines).

# Consequences

- The security of the reputation no longer depends on a list of trusted requesters, so the configuration problem of
  `dev` stops being a condition of correctness.
- A new honest worker is slower to reach full capacity: its bond is earned from its own rewards. This is the price of
  not asking for a deposit.
- Verification costs more on average than a pure reputation system would allow, because of the audit floor and the
  canaries. This is deliberate.
- The program gains a worker account and a larger reserve logic: more state, more tests, a new audit surface.
- Dependency on the chain grows: if the RPC is down or wrong, standing and reserve cannot be read. Several RPCs or a
  cross-check remain an open point from ADR 0009.
- `sil-reputation` stays as a local opinion for display and for peers' ordering, with no effect on allocation or money.

# Limits acknowledged

- An attacker with real capital who behaves honestly long enough can still buy standing. The defence is cost, not
  impossibility.
- A bond cap (`B_cap`) limits concentration but also limits how much a large honest operator can be trusted.
- Canaries cost money and trust a rule on who may inject them.
- A fleet of keys still exists; only the damage per key and the seats per fleet are bounded.

# Open points

- Who injects and funds canaries (the protocol from a fee, or requesters with a published commitment).
- Whether an optional deposit (to skip the probation) is allowed, and its cap.
- Account layout and the exact reserve curve `R(standing)` for workers.
- Number of verifiers per fragment and the form of `k(standing)`.
- Whether the saturation `C` is per pair only, or also per requester-subject neighbourhood.
- Floors, ceilings and smoothing of the dynamic thresholds of B5; the form of `p(score)` in B6.
- Cross-checking several Solana RPCs for the reads this ADR adds.

# Discarded alternatives

- **The first version of this ADR in full, first.** Ten phases and many unset values, with the main attack (disposable
  keys) left open.
- **Reputation alone, with no value at risk.** A record can be built and sold, or spent on one fraud.
- **Stake alone (no reputation).** It excludes small honest machines and ignores track record.
- **A trust graph (EigenTrust style) as a rule.** Heavy, hard to make deterministic, and sensitive to the first
  trusted nodes. Kept only as an offline alert (A3).
- **A central authority that scores machines.** Against the stated goal of an autonomous network.
