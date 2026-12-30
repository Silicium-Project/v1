# Security policy

## Supported versions

Only the version currently released from `main` (production) receives security fixes. The `dev` channel
is a pre-release used for testing: a report about it is welcome, but it is not a supported version.

## Reporting a vulnerability

**Do not open a public issue.** Report it privately through GitHub:
<https://github.com/Silicium-Project/v1/security/advisories/new>

If you cannot use GitHub, write to siliciumlab.project@gmail.com and say it is a security report. Do not put the details of a
vulnerability in a public message.

This repository is the entry point for the whole project, including the components that are still in
private repositories. Please include:

- what you found and which component it concerns (node, network protocol, API, desktop application,
  website, deployment scripts, Solana program);
- the steps to reproduce it, or a proof of concept;
- the version or commit you tested, and the environment (production, dev, local).

If you find a key, a seed, a token or a certificate that was committed by mistake, report it the same way
and do not use it.

## What to expect

- We aim to acknowledge a report within **7 days**.
- We tell you whether we accept it as a vulnerability, and why if we decline.
- We fix accepted reports as fast as the severity requires and ask you to keep the details private until a
  fixed version is available. We credit the reporter in the release notes unless asked not to.

## Scope

In scope: the code and the deployment scripts of this project, and the production site
(https://siliciumlabs.org).

Out of scope: the Solana devnet and its test tokens, the dev environment's test data, denial of service
by sheer volume, and social engineering of the maintainers.

What the system guarantees, and what it does not, is described in
[docs/security/guarantees.md](docs/security/guarantees.md).
