# Glossary

| Term | Meaning |
|---|---|
| **Requester** | Whoever submits a job and pays for it, with a Solana wallet. |
| **Worker** | A node that claims a fragment, computes it and publishes the result hash. |
| **Verifier** | A node selected to check a fragment it did not compute, and to approve or reject it. |
| **Node** | The program that takes part in the network (`silicium-node`, built with or without the Solana settlement). |
| **Daemon** | The background service of the desktop app that starts and supervises the local node. |
| **Workload** | A kind of computation the network knows, with its own split, execute and verify rules ([list](technical/workloads.md)). |
| **Job** | One request: a workload, an input, terms and a deposit. Its id is `SHA-256(job spec)`. |
| **Fragment** | A part of a job, claimed, verified and paid on its own. |
| **Claim** and **lease** | A worker's signed reservation of a fragment, valid for a limited time. An expired lease puts the fragment back into play. |
| **Quorum** | The odd number of verifiers that must approve a fragment ([verification](technical/protocol/verification.md)). |
| **Certificate** | The set of approvals that finalizes a fragment and lets anyone submit its settlement. |
| **Ledger** | The log of signed events every node rebuilds on its own ([ledger](technical/protocol/ledger.md)). |
| **Escrow** | The on-chain account that holds the deposit of a job until settlement or refund. |
| **Settlement** | The transaction that pays one fragment, once. |
| **Reserve** | The part of a reward held back and released later (10 days for a computation, 24 hours or 20 votes for a verification), so that a fault can still be penalised. |
| **Canary** | A known result hidden by the requester in a job, revealed later to check the job. It informs the requester only. |
| **Preflight** | The test a node runs on each workload at start; a failing workload is not offered. |
| **Reputation** | A node's score per dimension, computed from the ledger and the chain ([ADR 0013](adr/0013-multidimensional-bayesian-reputation.md)). |
| **Network id** | The namespace that keeps production and development nodes apart (`[network] network_id`). |
| **Pin** | The exact commit of a component recorded in `components.lock.json`. |
