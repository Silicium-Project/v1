# ADR 0013 — Reputation: one Bayesian trust model, assignment by decantation

**Amended by [ADR 0020](0020-fixed-trust-rules.md)** for the on-chain part: fixed parameters, known release dates, and
a canary is no longer a proof on the chain.

**Status**: third version, implemented in part on `dev` as of 2026-12-17: lots 0 to 4 of the rollout are merged in
`v1-network` and `v1-chain`; see "State of the code" at the end of the Rollout section. The first version
("Multi-dimensional Bayesian reputation and probabilistic claim assignment") delivered phase 1 (the deterministic
primitives of `sil-bayes`) and phase 2 (the resource vector `sil-workload-spec::Resources`). The second put a
security core first, but with many hand-set constants (`L0`, `κ`, `λ`, half-lives, `C`, quantile, `B_cap`, `γ`,
`p_min`…). This version keeps the second one's security goals and replaces those constants with **one Bayesian
model** whose parameters are learned from the ledger or derived from the money at stake.

ADR 0006, 0008, 0010 and 0012 stay in force until the lot that extends them (see Rollout).

## Context

What the network has on `dev` today:

- A local score per worker and per verifier (`sil-reputation`): `(good + 1) / (good + bad + 2)`, success weight 1 to 2
  by value, half-life 7 days, fed only by `trusted_requesters`. The list is empty on the `dev` nodes (governance
  reports of 2026-12-09), so every score stays at 0.5.
- An on-chain verifier score (ADR 0006): start 5 000, +100 per approved settlement, −1 000 per penalty, eligible from
  2 500. A reserve on verifier rewards (ADR 0010), confiscated on a proven contrary verdict (ADR 0012, 70/30).
- Claims: the ledger accepts the first valid claim in the order `(anchor_slot, issued_at_ms, id)` (ADR 0009); nodes
  wait their turn in a deterministic rank per fragment, `(load, sha256(job ‖ fragment ‖ peer))`, `r × 2 s` for rank `r`,
  at most 5 steps (network `2cd4194`). In practice one node computes each fragment.

Problems: a fresh key scores above a mixed honest record (free whitewashing); one key, one chance in the draws (Sybil);
evidence costs nothing to fake between colluders; a verifier is "right" when it agrees with a majority that can collude;
nothing stops a long record from being spent on one fraud; workers have no on-chain standing; there is no deposit, so
nothing is seizable but withheld rewards.

## Principles

1. **Trust is a posterior belief.** Every score is a posterior distribution computed by Bayes' rule from observations.
   There is one model; each metric is an instance of it.
2. **No hand-set constant.** Each parameter is learned from the ledger (empirical Bayes, predictive likelihood) or
   derived from the money at stake. The only convention is a reference hyperprior (Jeffreys).
3. **Evidence is worth its witness.** An observation weighs what the party attesting it is trusted for. Colluding
   newcomers vouching for each other produce almost no evidence.
4. **Integrity is a barrier, not a weight.** Fraud is never compensated by speed or capacity.
5. **Paid for work, trusted by belief.** A reward is units × rate. Belief decides what a node may be given and how much
   of its reward is withheld; it never changes the price of work done.
6. **Nobody is selected.** Each candidate computes its own verifiable ticket; the best rise by decantation, the others
   keep being measured.
7. **Deterministic where it governs.** Integer fixed-point arithmetic (`sil-bayes`), one snapshot per epoch, a seed
   nobody chooses. Floating point is for display only.
8. **Measured, never declared**, and **extensible**: a new metric is one declaration, not new engine code.

## Threat model

| Attack | Goal | Answered by |
|---|---|---|
| Disposable keys (Sybil) | many seats, many free claims | M2, M3, D1 (`L`), D4 |
| Whitewashing | shed a bad record | M2 (prior from measured newcomers) |
| Wash trading, collusion ring | build a record with accomplices | M3 (witness, pair), M6 |
| Lazy verifier | collect without checking | M1 (canaries), D3 |
| Farm then exploit | spend a record on one fraud | D4 (limit), D1 (`L`) |
| Grinding the draw | choose a favourable seed | D1 (posterior slot seed) |
| False penalty | harm an honest verifier | proof-based penalty (ADR 0012, unchanged) |

Out of scope: an attacker who works honestly long enough with real capital. The defence is that fraud never pays more
than what it forfeits (D4).

# Part 1 — The model

## M1. Observations and the metric registry

An observation `y_t` is a typed ledger event or a signed probe, with an age `a_t`, a **witness** and a **pair**
(subject, counterpart). Each metric is a declaration in a registry versioned with the network (its hash is announced
in presence, so all nodes compute the same thing):

```
MetricSpec { id, family, role, dimensions, extractor, witness, integrity }
```

- `family`: **Bernoulli** (rates, Beta prior), **LogNormal** (positive measurements, Normal-Gamma prior on the log),
  **Duration** (delays, Gamma prior).
- `role`: worker, verifier, requester, peer, delegator. `dimensions`: a mask over `compute`, `memory`, `network`,
  `storage` (0 to 100), the resource vector of phase 2 (formerly § 3 of this ADR; the comments in `tools/workloads/`
  that cite "ADR 0013 § 3" refer to it). Scores are kept per dimension, never per workload name.
- `integrity`: whether a bad value is also evidence of fraud (M4).

Initial catalogue (each line is one metric):

| Family | Metrics |
|---|---|
| Network | latency (RTT), acceptance delay, upload and download throughput, availability |
| Compute | result accepted, completed within lease, speed (units/s), timeliness |
| GPU / AI | memory fit per size step, GPU throughput, inference throughput, inference accuracy |
| Storage | retention (retrieval challenge), read and write speed, time to loss |
| Verification | verdict matches decision, **canary detection**, verdict within window, verification delay |
| Delegation | delegated task succeeded, choice better than expected, no linked delegate |
| Requester | funded job settled, abusive dispute |

Sources: a real job with a duration anchored on a Solana slot (ADR 0009), or a probe between two peers signed in the
ledger (below). **Canaries** (fragments with a committed known result) give verification a ground truth
that agreement with a majority cannot give.

**Probes (lot 5, first part).** A probe is a challenge-response between a prober `p` and a target `t`, outside any job:

- **Need.** `need(t)` = the pseudo-count of the prior of `t`'s metric minus its own evidence, rounded up. A known node
  needs none; forgetting brings the need back. No rate is fixed by hand.
- **Kinds.** Four kinds, each with its own draw, need and metric: `Latency` (availability and latency), `Throughput`
  (`PROBE_THROUGHPUT`, LogNormal), `Retention` (`PROBE_RETENTION`, Bernoulli, integrity) and `Gpu` (`PROBE_GPU`,
  LogNormal, `COMPUTE`). The need of a kind is the need of its metric.
- **Draw.** Once per window of 150 slots, a seed `H("sil/v1/probe-seed" ‖ kind ‖ slot hash)` is read from the chain.
  The pair is due when `H(seed ‖ p ‖ t) < 2⁶⁴ · need / (N · draws per epoch)`, `N` the number of keys in the epoch
  snapshot. A prober cannot choose its targets, and summed over an epoch a target gets about its need in probes.
- **Challenge.** `H("sil/v1/probe-challenge" ‖ seed ‖ p ‖ t)`, with the kind in the seed.
  - *Latency.* The target signs the challenge (`ProbeEcho`); the prober records `Answered { rtt, echo }` or `Silent`.
    An echo that does not verify counts as silence.
  - *Throughput.* The target returns `BULK_BYTES` (16 KiB) of payload derived from the challenge; the prober checks
    the bytes and records `Bulk { bytes, elapsed }`. Wrong or missing bytes count as silence.
  - *Retention.* The prober deposits `DEPOSIT_BYTES` (768) of data derived from its own signed label, once per window
    where the draw hits. Two windows later, if it deposited for that target, it asks for a 64-byte slice at an offset
    chosen by the challenge; the target answers from its store. A wrong or missing slice is `Recall { ok: false }`.
  - *Gpu.* The challenge gives two matrices `A`, `B` of size 128 over `Z/65521`. The target returns `C = A·B`
    (16 KiB, `u16` each). The prober checks `A·(B·r) = C·r` for two vectors `r` derived from its own signature of the
    challenge (`ProductCheck`), so the target cannot predict them; a wrong `C` passes with probability at most `1/p²`.
    The record is `Product { elapsed }`, with throughput in operations per second. A node without an accelerator answers
    `Busy`: the probe is silent. No node has an accelerator yet.
  - Every record is signed by the prober in a `ProbeRecord { version, window, slot hash, p, t, kind, sent_at, outcome,
    signature }`. Anyone verifies the signature; the latency echo and the bulk size are checked by the record rules.
- **Journal.** Probes travel on the gossip topic `v1/probes` (verified before relay) and in the catch-up request
  `Probes`. They are kept in a bounded log (`max_probes`), one per (window, prober, target, kind), purged after the job
  retention, and written to a separate disk store replayed at start. A target keeps the deposits it receives in a
  bounded store (4096 entries, oldest out); they are lost on restart.
- **Observations.** `availability` (Bernoulli, `Peer`, `NETWORK`, witnessed by the prober) and `latency` (Duration) from
  every latency probe, `throughput` (LogNormal, bytes per second) from every verified bulk transfer, `retention` (Bernoulli)
  from every recall, `gpu throughput` (LogNormal, operations per second) from every verified product. A silent throughput probe gives no observation: there is no value to weigh. The engine reads them
  with the job observations; the snapshot clock follows the latest probe.

## M2. Population and learned parameters

Recomputed per epoch from the ledger, identically on every node:

| Parameter | Meaning | Learned by |
|---|---|---|
| `η_m` (e.g. `μ_m, κ_m`) | prior of metric `m` = distribution of **newcomers** | moments with sampling-noise correction, or marginal likelihood |
| `δ_m` | forgetting factor | maximum predictive log-likelihood (replay the ledger) |
| `ρ_m` | correlation of outcomes inside one pair | between-pair dispersion |
| `τ_m` | transfer between dimensions | correlation across dimensions |
| `π_0, ε_m, φ_m` | share of fraudsters among newcomers, error rate of honest nodes, cheat rate of fraudsters | EM on the mixture (M4) |

A new key inherits the **measured** quality of newcomers: if newcomers turn bad, the prior of the next ones falls by
itself. To resist poisoning (a farm flooding the population), the population is estimated on keys weighted by the value
they have settled.

## M3. Weight of one observation

```
w_t = δ_m^(a_t) · ω_witness(t) · 1 / (1 + (n_pair − 1) · ρ_m)
```

- Freshness `δ^a ≤ 1`, with `a = max(0, now − t)`: an observation never counts more than once.
- Witness reliability `ω` (M6): evidence is worth whoever attests it.
- Pair independence: the `n`-th observation of one pair adds less. One pair contributes at most about `κ_pair + 1`
  observations, the old saturation `C`, now measured.

## M4. Integrity: one belief per node

A node is honest (rare errors, rate `ε_m`) or a fraudster (cheats, rate `φ_m`). Evidence from all roles adds up in
log-odds:

```
logit π_i = logit π_0 + Σ_t w_t · log( P(y_t | fraudster) / P(y_t | honest) )
```

A good event lowers `π`, a bad one raises it. A **proven fault** (signed contrary verdict, falsified result, canary
approved) is impossible for an honest node, so `π_i = 1` permanently, with no special rule.

## M5. Competence: one belief per metric and dimension

Conjugate update on discounted sufficient statistics:

```
η_(i,m,d) = η_(m,d) + τ_m · (evidence of i on other dimensions) + Σ_t w_t · T(y_t)
```

Bernoulli: `Beta(μκ + Σ w·y, (1−μ)κ + Σ w·(1−y))`. LogNormal: Normal-Gamma on `log y`, predictive Student-t. Duration:
`Gamma(a + k·Σ w, b + Σ w·y)`. Each family exposes three operations: **observe**, **posterior**, **quantile**.

## M6. Witness reliability

```
ω_i = (1 − π_i) · E[θ_i, verdict]     (canary detection weighs first)
```

`ω` depends on `π` and `θ`, which depend on `ω`: it is computed as a fixed point per epoch. Every weight is at most 1,
so the iteration converges, and on the same snapshot every node finds the same values.

# Part 2 — Decisions

## D1. The ticket

For fragment `f` of job `k`, each candidate `i` (fresh presence, right role and workload, memory fit
`P(fit | M_k) ≥ 1/2`) computes:

1. Seed: `g = SHA256(job ‖ f ‖ attempt ‖ b)`, `b` the hash of a Solana slot **after** the job's anchor. Neither the
   requester nor the worker can grind it.
2. One draw per metric: `u_(i,m) = (H64(g ‖ key_i ‖ m) + ½) / 2^64`, then `θ̃_(i,m) = Q_m(u_(i,m) | η_(i,m))`. This is
   Thompson sampling made deterministic: a well-known node draws near its mean, a newcomer draws widely.
3. Expected value of the work, with the job's resource vector `r_k` and work size `W_k`:

   ```
   Ũ = v_k · θ̃_accepted · θ̃_completed − c_k · W_k · Σ_d (r_(k,d) / Σ r_k) · τ̃_(i,d)
   ```

   `v_k` is the fragment value; `c_k` is the cost of delay declared by the requester (lamports per second), **0 by
   default**.
4. Uncovered fraud loss, with `S_i` the node's reserve: `L = π_i · max(0, v_k − S_i)`. `π` is used as is: it already is
   a probability, so this is the exact expected loss, and exclusion from large stakes is deterministic.
5. `ticket = Ũ − L`, in lamports. Both terms share the unit, so no weight is needed, and fraud cannot be bought back.

A newcomer (`S = 0`, `π = π_0`) cannot win a large fragment: even a perfect draw gives `v (1 − π_0)`. It wins when
better nodes are busy (load comes first in the rank) and on small fragments, where its handicap `π_0 · v` is tiny.
Each settled fragment grows its reserve, narrows its posterior and lowers `π`: it climbs the ladder of stakes without
anyone choosing it.

## D2. Claim rank and the single-claim property

The rank key becomes `(load, −ticket, peer)`; the delay `r × 2 s` (at most 5 steps) does not change. Two properties:

- **Safety (unchanged rule):** the ledger keeps accepting the first valid claim. The ticket only orders who claims
  first; it never decides which claim wins. If two nodes disagree on tickets, the worst case is duplicated work,
  never two winners.
- **Efficiency:** one node computes each fragment when nodes share the snapshot, as today. Conditions: beliefs read
  from the epoch snapshot, not live state; the seed varies per fragment; excluded candidates are removed by everyone.

Tests: "3 idle workers, 5 fragments → 5 executions" still passes; same snapshot ⇒ same rank on every node; different
snapshots ⇒ at most 2 executions and exactly 1 accepted claim.

## D3. Verifiers

Selected by the same ticket, with `v` = value judged and the verification metrics. The quorum grows while one more
verifier lowers the expected uncovered loss by more than its fee:

```
add verifier j  while  Δ( v · Π_(j in quorum) π_j  −  Σ S_j )⁺  >  fee_j
```

The audit floor and quorum size are thus derived from the stake. Canaries give the ground truth. This replaces the
unweighted draw of ADR 0010 and the bond-weighted draw of the second version (there is no deposit to weigh).

- **The quorum is fixed once, when the job is created.** The ledger cannot read `π` (each node has its own view of
  the chain), and a quorum that varied per verifier would let the first approver finalize a fragment that the program
  then refuses to settle. So the node that prepares the requester's terms applies the rule above to the verifiers
  online, with their on-chain `π` and reserve, ranked by `π` then reserve; `v` is the value of one fragment and
  `fee_j` the verifier reward for it. The result is odd (a majority always exists, ADR 0012) and at most 15. The
  requester signs it like the other terms; the ledger and the program then require exactly that many approvals.
- **Verifier `π` on-chain** replaces the ADR 0006 score: the same model as workers (D5), with its own configuration and
  population counters. Each approved settlement is a good outcome under every candidate half-life; a proven contrary
  verdict (ADR 0012) is a proven fault: `π = 1` for ever, the fault counted in the population, the whole reserve
  confiscated (70/30) and no later release. Eligibility is `π < 1`.
- **Canaries (voluntary requester).** A requester may slip into its job fragments whose result it already knows. It
  commits in the signed spec and in the escrow terms to a Merkle root with one leaf per fragment:
  `H(fragment ‖ result ‖ salt)` for a canary, the same with a random value for the others, so nobody can tell which
  fragments are canaries, nor how many. The job is not in the leaf: its identifier hashes the spec that carries the
  root. It pays them like the others. Once the job is settled, the requester reveals each canary in the ledger
  (`CanaryReveal`, signed by the requester, checked against the root); every node then scores the approvers of that
  fragment on the **canary detection** metric (success when the verdict matches the truth). If the settled result
  differs from the committed one, the leaf and its path prove the fault of the worker that submitted it and of the
  verifiers that approved it: `π = 1`, and their whole reserve goes to the requester (no honest majority exists on
  that fragment). The proof needs no signature: it checks itself and pays only the requester.

## D4. Money

- **Payment** = units × rate, for the work done.
- **Withholding** on each payment: `r_i = π_i`. A newcomer keeps much in reserve, a trusted node almost nothing.
  Release once the amount is outside the memory horizon `1 / (1 − δ)`.
- **Maximum slash at once** = the whole reserve `S_i`: restitution of what was wrongly paid first, the rest split as in
  ADR 0012 (70% to the requester, 30% to the approvers of the fragment). For a worker, the proof is its own signed
  `Submit` whose result differs from the settled one (D5); the settled result stands, so nothing was wrongly paid on
  that fragment and the restitution is zero.
- **Open-work limit** (node policy): `open value ≤ S_i + V_rep,i`, with `V_rep = recent mean earnings × memory horizon`,
  and at least one fragment. Stealing everything open then forfeits at least as much as it brings.

## D5. On-chain part

The program cannot recompute the model. Workers get an account like `VerifierAccount` (reserve, settled value, faults).
The program computes `π` from **on-chain evidence only** (settlements and proven faults), with the same equations in
integers and population parameters read from a configuration account updated per epoch. It enforces withholding and
slash. Allocation (D1–D3) stays a node policy computed from the signed ledger.

- **Proven worker fault.** The worker's own `Submit` event (`Domain::Event`), checked by the Ed25519 precompile in the
  same transaction, whose result differs from the settled result of the fragment. Valid only for workloads with one
  right result (`Recompute`, `Sampling`); never in tolerance mode. Anyone may send it. On-chain, `ε = 0` for this
  evidence: it is impossible for an honest node (M4).
- **Nobody writes the configuration.** The program learns it itself, once per epoch (24 h), from population
  counters spread over 16 shard accounts (`[worker-stats, shard]`, chosen by the worker key). Anyone may send the
  update; nobody chooses a value. A key enters the counters at its first settlement, so empty keys change nothing.
  - `π_0, φ`: EM on the honest/fraudster mixture, each key weighted by `1 + settled value` (M2). Keys without a fault
    are grouped by number of settlements (powers of two); a class is evaluated at its mean.
  - `δ`: the candidate half-life with the highest predictive log-likelihood, from the grid shared with the nodes
    (`sil_bayes::forgetting`). Each worker account keeps its evidence under every candidate; each event (settlement,
    proven fault) is predicted by the belief just before it and scored for every candidate: the ledger replay of M2,
    done online. Under 8 events, or on a tie, the longest (least forgetting).
- **Release** of a withholding once it is older than the memory horizon `1 / (1 − δ)` = half-life / ln 2 of the
  configuration in force. While `δ` = no forgetting, nothing is released.
- **Verifiers** follow the same rules with their own accounts (`[verifier-config]`, `[verifier-stats, shard]`): the
  program computes their `π` at settlement and refuses an approver with a proven fault (D3).
- **Canary proof** (`ProveCanary`): the escrow terms carry the requester's canary root (zero without canaries); the
  program checks the leaf and its path against it and the settled result of the fragment, then applies the proven
  fault to each accused key (the worker of the fragment, its approvers). An accused already at fault is skipped.
  The node serves the settled fragments of a job (`/v1/jobs/{id}/settled`: result, worker, approvers) so that the
  requester can compare.
- **Compute.** `π` in 128-bit fixed point is costly on BPF: 200 000 to 350 000 units for one settlement, about
  270 000 for a canary proof (measured on a local validator). Settlement, penalty and canary proof transactions ask
  for the maximum compute budget (1 400 000 units).

# Validation

A simulation comes first, as a test harness on the deterministic crates. It models a Sybil farm, a collusion ring, a
lazy verifier, whitewashing, wash trading and farm-then-exploit. Acceptance criteria:

1. For every modelled attacker, the expected net gain is zero or negative, fees and forfeited reserve included.
2. An honest newcomer reaches full capacity after a bounded, stated number of settled fragments.
3. The learned parameters converge on the simulated ledger and recover the parameters used to generate it.
4. Bit-for-bit determinism across nodes for beliefs, tickets and ranks; exactly one accepted claim per attempt.

# Rollout

0. **No format change.** Generic engine in `sil-reputation` (families, registry, M2–M6); evidence from settled
   fragments without `trusted_requesters` (the list stays an optional local filter); the simulation.
1. **No format change.** Ticket-based claim rank (D1, D2) in the node, seed from a posterior slot.
2. **Incompatible deployment:** worker account, withholding `r = π`, whole-reserve slash, configuration account (D4, D5).
3. **Incompatible deployment:** verifier `π` on-chain (replaces ADR 0006), verifier ranking by ticket, quorum rule
   (D3) computed at job creation.
4. **Incompatible deployment:** canaries committed by the requester and their on-chain proof; then probes and the
   remaining metrics of the catalogue, one declaration each.

Probes (latency, availability, throughput, retention) are wired in `v1-network` as described in M1 (catch-up, gossip,
echo, bulk, deposit and recall requests, disk log, belief observations), with unit tests; they have not yet run on a
multi-node network. The GPU probe (`Product`, Freivalds check, metric `PROBE_GPU`) is implemented, but no node has an
accelerator: the target answers `Busy` by default, and the GPU runtime is not in the node.

## State of the code (2026-12-17)

Checked against `v1-network` `fbb62a3`, `v1-chain` `745bbbb` and the `dev` branches of `v1-web` and `v1-api`.

- **Merged in `dev`**: lots 0 to 4 in `v1-network` and `v1-chain` (reputation engine, ticket-based claim rank, worker
  account and reserve, whole-reserve slash, epoch configuration account with a `SlotHashes` seed, verifier `π`
  on-chain, verifier ranking by ticket, canaries and their on-chain proof). In `v1-web`, the requester's canary
  commitment, reveal and proof, and the canary root in the `Open` instruction.
- **Merged in `dev`, API side** (`v1-api#3`, 2026-12-17, deployed to the development environment the same day):
  - `GET /v1/jobs/{id}/settled`, on-chain settlements of a job for its requester. The canary panel of the website
    calls it. Before the merge the development API answered 404; it now answers 401 without a session.
  - The quorum taken from the node (`/v1/network/quorum`, rule D3 on `π` and on-chain reserves), which replaces the
    count-based rule of `a8bc51b` (the largest odd number at most `min(3, available verifiers, 15)`). One bound
    was added: the node counts every verifier online, the claimant included and without looking at the workload,
    and the ledger holds a job to exactly `k` verifications. The terms therefore take `min(k from the node,
    available verifiers without the claimant)`, odd and at most 15. On a small network the job asks for fewer
    verifiers instead of waiting for ones that do not exist. When the node does not answer the route, the rule of
    `a8bc51b` stays. A test covers 9, 4, 2 and 0 verifiers online, and a silent or invalid node.
  - Not verified: the quorum that the live development network returns, which needs a signed-in session.
- **Devnet**: the program was last deployed on 2026-12-12 (11:15 UTC), after the last change to its sources
  (lot 4, 2026-12-10), so the deployed program matches lots 2 to 4. The earlier text of this ADR said that nothing
  was deployed. Not verified: that every node of the development environment runs the matching network revision.
- **Open**: the later parts of the catalogue ("probes and the remaining metrics, one declaration each") and the
  items under "Open points" below.

# Consequences

- No list of trusted requesters is needed for correctness. No constant to tune by hand: parameters move with the
  network, and a change of behaviour of newcomers changes their prior.
- A newcomer starts slowly: small stakes, most of its reward withheld. This is the price of having no deposit.
- Each epoch costs a fixed-point pass over the ledger (estimation and witness fixed point).
- The program gains a worker account, a configuration account and the integer belief of D5.

# Limits acknowledged

- Population estimates can be poisoned; weighting by settled value limits it, it does not remove it.
- At genesis every node has the same prior; the witness fixed point starts slowly.
- Weighting by settled value biases `φ` low (fraudsters caught late weigh more), on the nodes and on-chain alike.
- Without an observed fault, `δ` stays at no forgetting and withholdings are not released (D4, D5).
- A worker fault proof pays every approver in one transaction: at most 5 approvers fit in 1 232 bytes. A canary proof
  at full depth (256 fragments) carries at most 4 accused per transaction; more take several transactions.
- The quorum is computed from the view of the node that prepares the terms. A requester can lower it for itself; it
  only bears its own risk.
- A canary only helps a requester that knows the right result, by computing it itself or from an earlier job.
- An attacker with capital and patience can still buy standing; the defence is cost, not impossibility.

# Open points

- Probe echoes: the target answers an echo, a bulk or a product only for the current window: `(window, slot hash)` must
  equal the target's own window seed, read from the chain (no RPC on the answer path). An old challenge is refused, so
  an old echo cannot be replayed. A target that has not read the current window yet stays silent for a few seconds at
  each window boundary. The prober reports its own round-trip, so latency is weighted by the prober's witness
  reliability (M6) only.
- **Model memory (separate lot).** The model keeps every observation (jobs and probes) in memory, and the learners
  read the whole raw history each epoch (`population::learn`, `transfer`, `integrity`). Probes grow this as N² pairs per
  epoch. Bounding probes alone would be inconsistent with jobs, so the fix is one lot for the model:
  - newcomer prior: per-key sums of the first epoch, aggregated (exact);
  - pair correlation: per-pair n, Σ, Σ² (exact);
  - half-life: predictive likelihood needs the raw rows of the learning window, so the window must be chosen (a decision
    to make; a fixed length would be a hardcoded value);
  - dimension transfer and integrity (EM): to be read and rewritten the same way;
  - beliefs must be checked against test vectors before and after.
- Canaries injected by someone other than the requester (funded by the network).
- The canary plan lives only on the requester's device: a lost browser loses the reveal.
- Epoch length, and the exact sufficient statistics stored per node in the ledger snapshot.
- **GPU probing is disabled** (`KINDS` in `probe_loop.rs` leaves out `Gpu`). No node has an accelerator, so every GPU
  probe would be silent: it would take slots of the round and fill the signed log and gossip with empty records. The
  kind is still verified on receipt, and the code stays. Re-enable it by adding `ProbeKind::Gpu` back to `KINDS` once a
  node answers `Product`.
- GPU runtime: `product` returns `None` by default. A node with a GPU must provide it (wgpu or CUDA, to be chosen).
  The probing of silent GPU peers is switched off (above); a 'no capability' signal is still to be designed. The registry hash changes with `PROBE_GPU`: incompatible with the previous network.
- Retention deposits are kept in memory: a target that restarts fails recalls, which the model reads as a fault. A
  durable store and a rule for legitimate restarts are still to be designed.
- Cross-checking several Solana RPCs for the reads this ADR adds.

# Discarded alternatives

- **The second version's constants** (`L0`, `κ`, `λ`, quantile 20 %, two half-lives, `C`, `B_cap`, `γ`, `p_min`):
  each was a guess to tune; here each becomes a learned parameter or a consequence of the stake.
- **Global weights per metric.** Arbitrary, and they let speed compensate fraud. Weights come from the task's own
  resource vector and delay cost.
- **A bond-weighted draw.** There is no deposit; the reserve and `L` play its role.
- **Explicit selection of the best node.** It concentrates work and stops measuring the others; decantation keeps
  exploring in proportion to uncertainty.
- **A central authority that scores machines.** Against the goal of an autonomous network.
