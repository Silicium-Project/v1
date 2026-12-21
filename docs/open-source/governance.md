# Governance

**Status: draft (2026-12-21), to be confirmed by the team.** It writes down how decisions are made today
and proposes what happens after the EIP. When the team confirms a point, remove "proposed" from it in the
same pull request.

See also: [scope of the opening](scope.md), [public roadmap](roadmap.md), [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Who is who

| Role | Who | Rights |
|---|---|---|
| **Integrators** | GitHub team `Silicium-Project/integrators` (the student team today) | Approve and merge pull requests, promote `dev` to `main`, tag releases, accept ADRs |
| **Program owner** | The integrator who deployed the Solana program | Reviews every change to the program and the payment path, holds the upgrade authority |
| **Contributors** | Anyone who opens an issue or a pull request | Propose changes; their work is reviewed like any other |

Keys that sign releases, deploy servers or upgrade the program are held by integrators only and never
stored in a repository ([keys](../security/keys.md)).

## How a decision is made

| Kind of change | Who decides | How |
|---|---|---|
| Documentation, tests, bug fix, small usability fix | One integrator other than the author | Review of the pull request ([CONTRIBUTING.md](../../CONTRIBUTING.md)) |
| A new feature of the website, the desktop app or the API, a new workload | The integrators | An issue first; the pull request is merged once an integrator other than the author approves it |
| Protocol: ledger format, verification, reputation, penalties, settlement, network messages | The integrators, by an ADR | A draft ADR in `docs/adr/` (status "proposed"), discussed in its pull request, then marked "accepted" before any code that depends on it is merged |
| Solana program and the payment path | The integrators, with the program owner's approval | Same as the protocol; the program owner must approve |
| Release to production (`dev` → `main`) | One integrator | After a verified backup ([backup](../operations/backup.md)) |
| Who is an integrator | The integrators, unanimously | A pull request that records the change in this page |

**Disagreement.** The author and the reviewer try to agree in the pull request. If they do not, the other
integrators decide by simple majority. For the protocol, the outcome is written in the ADR, with the option
that was not chosen and why.

**Reverting.** Any integrator may revert a change that breaks `dev` or production without waiting for a
decision. The revert says why, and the change comes back through a new pull request.

## How an outside contributor becomes an integrator

Proposed: after at least three merged pull requests that were not documentation-only, an integrator may
propose the contributor; the other integrators decide unanimously. A new integrator starts with the review
rights on `dev`; promoting to `main` and access to keys come later, by a separate decision.

## After the EIP

Proposed, to be decided by the team before the end of the EIP:

1. **The public repositories stay public under MIT.** Nothing that is opened is closed again.
2. **Each integrator says whether they keep maintaining**, and how much time they give. The answer is
   written in this page with its date.
3. **If at least one integrator stays**, the project goes on with the rules above. The response times of
   [CONTRIBUTING.md](../../CONTRIBUTING.md) are updated to what that person can promise.
4. **If nobody stays**, the repositories are archived on GitHub (read only). The README says so at the top,
   with the date and the last working version. The servers (website, test nodes) are stopped, after a
   notice on the website of at least 30 days. The devnet program is left as it is: it holds no real money.
5. **Mainnet** is not launched by the student team. It needs the reputation model finished, the verifier
   draw seed fixed and an external review (see the [roadmap](roadmap.md)).
6. **The domain and the accounts** (domain name, GitHub organisation, e-mail address) are transferred to
   whoever keeps maintaining, or kept until the archive notice expires.

## What we publish about ourselves

- The [roadmap](roadmap.md) is updated when an item changes state.
- Decisions are the ADRs in `docs/adr/`.
- Contributors are listed in [CREDITS.md](../../CREDITS.md).
