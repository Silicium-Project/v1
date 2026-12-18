# Scope of the opening

**Status: draft (2026-12-17).** The decision to keep the components private for now is made. The reasons and the
opening order below are proposed and must be confirmed by the team.

"Opening" a project is not making a repository public: it means preparing it for people who have never worked on
it. This note says what is open today, what stays closed and why, what we accept proposals on, and what has to be
true before a component is opened.

## What is public today

| Repository | Visibility | What it holds |
|---|---|---|
| `v1` | **public**, MIT | Meta-repository: architecture decisions (ADRs), documentation, release workflow, packaging and deployment scripts, pinned versions of every component |
| `Workbench` | public, **archived** | Older prototype, read-only, kept for history |
| `v1-network`, `v1-chain`, `v1-api`, `v1-web`, `v1-desktop` | **private** | The code: P2P protocol and node, Solana program and adapter, API, website, desktop app |

So today the architecture, the decisions and the documentation are open; the code is not. The README of `v1`
already says the network repository is "private (public later)".

## Decision: components stay private for now

Reasons (to confirm):

- **The protocol is still moving.** The reputation model (ADR 0013) is merged in the network and chain
  repositories but not finished, and the ledger migration (ADR 0014) is only proposed. An outside contribution
  would land on code that changes weekly.
- **It is security and money sensitive.** Verification, penalties, settlement and the Solana program decide who is
  paid. It runs on devnet today; a mistake accepted from outside has a higher cost than in a normal library.
- **We cannot review outside work yet.** The team is three people. The rule "every PR is approved by another
  member" is written but not enforced, and CI does not block merging.
- **An outsider cannot install it.** The components are pinned as private submodules, so nobody can follow the
  installation documentation from a clean machine.

None of these is permanent. The conditions to lift them are listed below.

## What we accept proposals on, and what we keep

Applies from the day a component is public.

| Area | Position | Why |
|---|---|---|
| Documentation, typos, translations (the site has French and English texts) | **Open**: PR directly | Low risk, easy to review, good first contribution |
| Tests: a missing test, an invalid-input case | **Open**: PR directly | Raises quality without touching behaviour |
| Bug reports with reproduction steps | **Open**: issue | A reproducible report counts as a contribution |
| Error messages, logs, small usability fixes | **Open**: issue first, then PR | Small, but must match the existing wording and logging rules |
| New workloads (types of computation) | **Discuss first**: issue | Each one adds code that nodes run on other people's machines; the sandbox and verification rules apply |
| Website and desktop app features | **Discuss first**: issue | Product choices stay with the maintainers |
| Protocol: ledger format, verification, reputation, penalties, settlement | **Kept**: maintainers decide through an ADR | A change breaks compatibility between nodes and moves money; it needs a written decision, not a patch |
| Solana program and the payment path | **Kept**: maintainers only | Funds and on-chain state; reviewed with the program owner |
| Release signing keys, production servers, secrets, deployment accounts | **Never open** | Not in any repository; only the integrators hold them |

A proposal on a "kept" area is welcome as an issue or an ADR draft. It is not merged as a pull request without a
decision.

## Who decides

The integrators (GitHub team `Silicium-Project/integrators`) validate every change that reaches `dev` or `main`;
see `CONTRIBUTING.md`. A disagreement is settled by the integrators; for the protocol it goes through an ADR.

## Conditions to open a component

| Condition | State |
|---|---|
| `LICENSE` file in the repository | only `v1` has one |
| No secret in the history | checked on all repositories, none found |
| Installable from public sources, with no private submodule | no |
| Branch rule on `main` and `dev` (CI blocks, review by another member) | prepared, not applied |
| README and contribution guide readable by outsiders | partial |
| 5 open issues, 3 for newcomers, labelled | no |
| Someone outside the team can install it from the docs (reproducibility test) | not done |

## Proposed order

1. **`v1-web`**: the website is the safest to open (documentation and translations are natural first
   contributions) and needs the least protocol knowledge.
2. **`v1-network`**: the core of the project, once the reputation work is merged and the branch rule applies.
3. **`v1-api`, `v1-desktop`**: after the network, since they depend on it.
4. **`v1-chain`**: last and with the program owner, because of the funds involved.

## Next review

When the branch rule is applied and a second member can review, or at the end of the EIP, whichever comes first.
