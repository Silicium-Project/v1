# Functional specification

What Silicium must do, for whom, and within which limits. Each requirement has an id and points to the
page that describes it in detail; this page does not repeat those details. Words in bold are defined in
the [glossary](glossary.md). State on 2026-12-21, `dev` branches; unfinished items are in the
[roadmap](open-source/roadmap.md).

## Actors

| Actor | Uses | Goal |
|---|---|---|
| **Requester** | website, Solana wallet | have a computation done and pay only for verified results |
| Machine owner | desktop app or a standalone node | lend a computer and be paid for verified work |
| **Worker** and **verifier** nodes | the node | compute, check and sign, following the protocol rules |
| Operator | VPS scripts, release workflow | run the website, the API and the test nodes |
| Contributor | the public repositories | read, test and propose changes ([CONTRIBUTING.md](../CONTRIBUTING.md)) |

## Functional requirements

### Accounts and machines

| Id | Requirement | Described in |
|---|---|---|
| F1 | A user signs in with a Solana wallet signature, or with e-mail and password. | [API](user/use-the-api.md#sign-in) |
| F2 | A user can export their data, unlink their wallet and delete their account. | [API](user/use-the-api.md#routes) |
| F3 | A user links a computer to their account with a one-time code, sees their machines and removes one. | [Desktop app](user/desktop-app.md) |

### Submitting a job

| Id | Requirement | Described in |
|---|---|---|
| F4 | The requester picks a **workload** from a fixed list and an input within its size limit; no user code is accepted. | [Workloads](technical/workloads.md) |
| F5 | The website shows the terms (fragments, rewards, **quorum**, leases) and the deposit before any signature. | [Architecture](technical/architecture.md#life-of-a-job) |
| F6 | The requester signs the job and funds the **escrow** with their own wallet; the service never signs for them. | [Guarantees](security/guarantees.md#3-before-you-approve-a-deposit) |
| F7 | The requester follows the job state and downloads the result; only the signer's account sees its jobs. | [API](user/use-the-api.md#job-states) |
| F8 | The requester can cancel a job, and recover the unpaid balance after the deadline plus 24 hours. | [Settlement](technical/protocol/settlement.md) |

### Computing and verifying

| Id | Requirement | Described in |
|---|---|---|
| F9 | A job is split into **fragments**; each is claimed with a **lease**, and an expired lease puts it back into play. | [Ledger](technical/protocol/ledger.md) |
| F10 | A node offers a workload only if its files are present and its **preflight** passes. | [Node](technical/node.md#capacity) |
| F11 | A result is accepted only when an odd number of verifiers, other than the worker, approve it. | [Verification](technical/protocol/verification.md) |
| F12 | Every decision is a rule over signed events that any node can recompute; there is no coordinator. | [ADR 0007](adr/0007-no-committee.md) |

### Payment

| Id | Requirement | Described in |
|---|---|---|
| F13 | Each fragment is paid once, on chain, on the approvers' signatures. | [Settlement](technical/protocol/settlement.md) |
| F14 | Part of each reward is held in **reserve**; a proven fault (minority vote, contradicting result) is penalised from it. The share and the release dates are fixed. | [Guarantees](security/guarantees.md#4-escrow-rules) |
| F15 | A node's **reputation** decides how much work and trust it gets. | [ADR 0013](adr/0013-multidimensional-bayesian-reputation.md) |

### Running a machine

| Id | Requirement | Described in |
|---|---|---|
| F16 | The desktop app installs, starts and supervises the node, and updates itself only when no computation is running. | [Desktop app](user/desktop-app.md), [website and desktop](technical/web-and-desktop.md) |
| F17 | A node can run without the app, from a package or a binary, with a configuration file. | [Run a node](user/run-a-node.md), [configuration](user/configuration.md) |
| F18 | Anyone can see the public state of the network. | [API](user/use-the-api.md#routes) |

## Non-functional requirements

| Id | Requirement | Described in |
|---|---|---|
| N1 | Platforms: Windows and Linux (x86-64). macOS is not supported. | [README](../README.md#what-silicium-does-not-do) |
| N2 | Money: Solana devnet only; no real value is at stake. | [Guarantees](security/guarantees.md) |
| N3 | Privacy: inputs and results are visible to the nodes that take part; no private data. | [Guarantees](security/guarantees.md#6-privacy) |
| N4 | Isolation: untrusted files are parsed inside WebAssembly; workloads are a fixed list. | [Isolation](security/sandbox.md) |
| N5 | Execution at least once, payment exactly once; duplicate events are ignored. | [Guarantees](security/guarantees.md#1-execution-and-payment) |
| N6 | Input sizes are bounded per workload (4 KiB to 32 MiB); the API rate-limits each client address. | [Workloads](technical/workloads.md), [API service](technical/api-service.md#limits) |
| N7 | Production and development never share nodes: separate network ids, paths and services. | [Deployment](operations/deployment.md) |
| N8 | No delay is guaranteed: a job waits for available workers and verifiers. | [README](../README.md#what-silicium-does-not-do) |
| N9 | Every release passes the test suites of all components before it is deployed. | [Tests and CI](technical/testing.md) |
