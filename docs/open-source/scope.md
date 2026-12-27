# Scope of the opening

**Status: updated on 2026-12-27.** The team confirms it by approving the pull request that changes this page.

"Opening" a project is not making a repository public: it means preparing it for people who have never worked on
it. This note says what is open today, what stays closed and why, what we accept proposals on, and what has to be
true before a component is opened.

## What is public today

| Repository | Visibility | What it holds |
|---|---|---|
| `v1` | **public**, MIT | Meta-repository: architecture decisions (ADRs), documentation, release workflow, packaging and deployment scripts, pinned versions of every component |
| `Workbench` | public, **archived** | Older prototype, read-only, kept for history |
| `v1-network`, `v1-chain`, `v1-api`, `v1-web`, `v1-desktop` | **private** | The code: P2P protocol and node, Solana program and adapter, API, website, desktop app |

So today the architecture, the decisions and the documentation are open; the code is not yet.

## Decision: open one repository at a time, `v1-network` first

`v1-network` holds the protocol, the node and the workloads. With `v1`, it is enough to run a network on one
machine, change the protocol code or add a type of computation. It opens first, once the conditions below are met.

The other components stay private for now:

- **They are not needed to work on the network.** A local network runs without the website, the API or the chain.
- **Some of them handle money.** The Solana program decides who is paid. It runs on devnet today; it is opened
  after its own security review.
- **We are three people.** Each open repository brings issues and reviews to answer. Opening one at a time keeps
  our [response times](../../CONTRIBUTING.md#response-times) realistic.

Opening cannot be undone: the history and the pull requests become readable by everyone. So each repository is
checked for secrets, history included, before it is opened.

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

State for `v1-network`, on 2026-12-27:

| Condition | State |
|---|---|
| `LICENSE`, security policy and contribution guide in the repository | written, in review |
| No secret in the history | checked by patterns on all branches and pull requests, none found |
| Usable from public sources, with no private repository | yes with the local network tool, in review |
| No data sent to our servers unless the user asks for it | written, in review |
| Branch rule on `main` and `dev` (pull request, approval by another member) | applied the day it opens: GitHub offers it for free on public repositories only. Active on `v1` since 2026-12-22 |
| Open issues for newcomers, labelled `good first issue` | written, published the day it opens |
| Someone outside the team can install it from the docs (reproducibility test) | not done |

## Order

1. **`v1-network`**: see above.
2. **`v1-web`**: low risk; documentation and translations are natural first contributions.
3. **`v1-chain`**: people deposit funds in this program, so they must be able to read it. After its security review.
4. **`v1-api`, `v1-desktop`**: later, not needed by contributors for now.

## Next review

When `v1-network` opens, then before each other repository.
