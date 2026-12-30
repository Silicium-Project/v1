# Public roadmap

**Status: draft (2026-12-17), to be confirmed by the team.** It lists directions, not promises: there are no dates,
because the team is small and the protocol is still moving. Each item points to the decision record (ADR) that
holds the details. When an item changes state, this page and the ADR change in the same pull request.

See also: [scope of the opening](scope.md) for what is public and what we accept proposals on.

## Where we are

- A peer-to-peer network of Rust nodes runs jobs split into fragments. Results are verified by other nodes before
  they are accepted (ADR 0002, 0004, 0005).
- A Solana program (devnet) holds escrow, rewards and penalties (ADR 0008, 0010).
- A public development environment runs the latest code; a separate production environment exists with its own
  desktop app channel. The desktop app and the website are published.
- A job has run across two separate nodes on the development network.

## Now: in progress

The state below comes from the code on `dev` (2026-12-17) and from the ADRs, which were updated to match it.

| Item | State on `dev` | Reference |
|---|---|---|
| Bayesian reputation: one trust model for workers and verifiers, assignment by ticket | Lots 0 to 4 are merged in the network, chain and website repositories: reputation engine, claim rank by ticket, worker account and reserve, verifier trust on-chain, canaries. The program is deployed on devnet (2026-12-12). The API serves the on-chain settlements route and takes the verifier quorum from the node (ADR 0013, D3), bounded by the verifiers online, since 2026-12-17. Not finished: the later metrics of the catalogue are open | ADR 0013 |
| Probes between peers (latency, availability, throughput, retention) | Wired in the node with unit tests; not yet run on a multi-node network | ADR 0013, M1 |
| Network reachability behind home routers | Active work: discovered relays, remembered peers, inbound reachability (merged 2026-12-16) | network repository |
| Repository quality: written test policy, CI regressions page, branch rule | Policy and page written; the branch rule is active on `v1` since 2026-12-22, and comes to each component when it opens | `docs/technical/testing.md`, `ci-regressions.md` |
| Opening the project: licence, security policy, contribution guide, scope | MIT licence, security policy and contribution guide in place; `v1-network` opens first, the other components later | [scope.md](scope.md) |

## Built, with a known gap

| Item | What exists | What is missing | Reference |
|---|---|---|---|
| Withhold part of verifier rewards | Reserve, fixed share, automatic release, penalty on the job at fault, verifier draw | The draw seed is the `Submit` id fixed by the claimant, not a slot hash nobody chooses alone | ADR 0010 |
| Untrusted files in WASM | Render engine and PDF text run in WASM, same isolation on every system, parity tests; both modules bundled in the desktop app | Workloads other than rendering and PDF were not examined | ADR 0011 |
| One batch workload with operators | `batch/resize`, `batch/embed`, `batch/pdf-text`, `batch/classify`; catalogue and shared input on the website; old identifiers closed to new jobs | Test vectors for `batch`; a page per operator and a catalogue by category are not verified | ADR 0017 |
| Node observability and governance | Signed report collector, governance stream, `/gouvernance` page | The milestone stays open: physical clients, the new domain, external supervision, remaining failure scenarios | ADR 0015 |

## Later: proposed, to validate

| Item | Open question | Reference |
|---|---|---|
| Ledger migration between versions | Nodes cannot upgrade the ledger format without it; no migration code exists | ADR 0014 |

## Known limits we want to remove

- **Autonomy of the network.** Two nodes behind home routers did not always reach each other directly; relay and reachability work is recent and still being checked. The goal is a
  network that works without any central server: the servers we run are test nodes and the website host, never a
  required relay.
- **Mainnet.** The program runs on devnet. Moving to mainnet is not planned until the reputation model is finished, the verifier draw
  seed is fixed and the whole has been reviewed from outside.
- **Review capacity.** Every change is approved by another member. GitHub enforces it on `v1`; on the components it
  is a team rule until they are public.

## How to follow and take part

- Decisions are the ADRs in `docs/adr/`. A change of direction starts there; who decides what is in
  [governance](governance.md), with the plan after the EIP.
- Questions and security reports: see `README.md` and `SECURITY.md`.
- Contributions: see `CONTRIBUTING.md` and the areas open to proposals in [scope.md](scope.md).
