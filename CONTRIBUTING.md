# Contributing

Questions before you start, or a contribution you are not sure fits: write to siliciumlab.project@gmail.com, or open an
issue.

Everyone who takes part follows the [code of conduct](CODE_OF_CONDUCT.md).

## What we accept

The full table, with the reasons, is in [the scope of the opening](docs/open-source/scope.md). In short:

| You want to… | Do this |
|---|---|
| Fix documentation, a typo or a translation (the website has French and English texts) | Open a pull request directly |
| Add a missing test or an invalid-input case | Open a pull request directly |
| Report a bug | Open an issue with the steps to reproduce, what you expected and what happened |
| Improve an error message, a log line or a small usability detail | Open an issue first, then a pull request |
| Add a workload or a feature of the website or the desktop app | Open an issue to discuss it before writing code |
| Change the protocol, verification, reputation, penalties or settlement | Open an issue or a draft ADR in `docs/adr/`; the maintainers decide |

We refuse, whatever their quality:

- changes to the Solana program or the payment path from outside the team;
- a pull request that changes the protocol without an accepted ADR;
- a pull request with several intents, or without a test when it fixes a bug;
- anything that adds a key, a seed, a token or a secret to a repository;
- a dependency whose licence is not compatible with MIT (see `docs/licensing/license.md`).

Issues labelled `good first issue` are chosen to need no knowledge of the protocol.

## How to submit

1. For anything beyond a typo, open or pick an issue and say you are working on it.
2. Fork the repository, then create a branch from `dev` (see [Branches](#branches)).
3. Make one change, with its test, and run the checks of the component locally
   ([Tests and CI](docs/technical/testing.md)).
4. Open a pull request towards `dev`. Fill in the template; the title follows the
   [commit format](#commits).
5. A maintainer reviews it. Answer the comments with new commits; do not force-push during review.
6. The maintainer merges once it is approved and CI is green. Your name stays in the commit history
   and in [the credits](CREDITS.md).

## Response times

Targets, not guarantees: the team is three students.

| What | Target |
|---|---|
| First answer to an issue | 3 working days |
| First review of a pull request | 1 working day for team members, 3 working days from outside |
| Security report | see [SECURITY.md](SECURITY.md): acknowledged within 7 days |

If you get no answer within a week, write to siliciumlab.project@gmail.com.

## Roles

The **integrators** (GitHub team `Silicium-Project/integrators`) validate every change that reaches
`dev` or `main` of this repository. Since nothing is deployed without a pin update here, this is the
single gate for dev and production. Joining or leaving the team is how validation rights change.

- Nobody pushes to `dev` or `main` directly, integrators included: every change goes through a pull
  request and green CI.
- Every pull request, whoever wrote it, is approved by a team member **other than its author** before it
  merges. The reviewer leaves comments on what they checked or asked to change: approving without a
  single comment is not a review.
- The "Claude Approvals" check (`.claude/approvals.yml`) and automated reviews are advisory. They do not
  replace the review by another member.
- The author merges after that approval and green CI.
- A review that led to a change before merging is kept in the pull request history: it is evidence of
  how the project is reviewed.
- Only an integrator promotes `dev` to `main` (production) and tags the release.
- Review target: within one working day.

## Branches

- Branches start from `dev`, live a few days at most, and are deleted after merge.
- Names: `feat/<topic>`, `fix/<topic>`, `chore/<topic>`, `docs/<topic>`.
- Pull requests are squash-merged: the pull request title becomes the commit message on `dev`.

## Atomic changes

A pull request carries **one intent**: one feature, one fix, or one pin update for one feature.

- It can be reverted on its own without breaking anything else.
- It passes CI on its own.
- It stays reviewable: about 400 changed lines at most, excluding generated files and lockfiles.
  Above that, split it.
- No catch-all pin updates ("bump everything on dev").

## Changes across components

A feature that spans several components (for example `network`, `chain` and `apps/web`):

1. One pull request per component, each atomic, merged on the component's `main` branch.
2. One pull request in this repository, `feat: <feature>`, that updates every affected pin together
   (gitlink and `components.lock.json`) and links the component pull requests.

When `network` changes, the `rev` of `v1-network` in `chain/*/Cargo.toml` must match the network pin:
`tools/check-pins.py` fails otherwise. Once every component works on a single `main` branch, the
repository variable `SIL_STRICT_PINS=true` also makes CI reject pins that are not on the component's
`main` or do not come from a merged pull request.

## Commits

- English, [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary`.
- Types: `feat` (new behaviour), `fix` (bug fix), `docs`, `test`, `refactor` (no behaviour change),
  `perf`, `chore` (tooling, pins, versions), `ci`, `build`, `deps`.
- The scope is the component or crate (`node`, `api`, `web`, `desktop`, `program`, `release`…).
- The summary is in the imperative, lower case, without a final period, under 72 characters.
  Example: `fix(node): refuse a claim anchored after the job deadline`.
- The body, when needed, says why the change is made and what it gives up.
- One git identity per person, the same on every machine.
- Never commit a key, a seed (`node.seed`), a token, a signing certificate or an `.env` file.
