# Contributing

Questions before you start, or a contribution you are not sure fits: write to siliciumlab.project@gmail.com, or open an
issue.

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
- One git identity per person, the same on every machine.
- Never commit a key, a seed (`node.seed`), a token, a signing certificate or an `.env` file.
