# Website and desktop application

## Website (`v1-web`, Vue and Vite)

Public pages, network status, downloads, submission and job pages. The wallet signs once: the deposit
transaction, which is also the signature of the job
([ADR 0018](../adr/0018-single-signature.md)). The page needs a linked wallet and checks that the
connected wallet is that one before any deposit.

Chat jobs can use a **session**: the wallet funds a temporary key kept in the browser session, which
then signs and deposits without prompts.

The escrow program and RPC are set at build time (`VITE_ESCROW_PROGRAM`, `VITE_SOLANA_RPC`), devnet by
default.

## Desktop (`v1-desktop`, Tauri)

The window shows its own interface (`src/desktop` of `v1-web`): one page each for the activity, the
tasks, the payments, the reputation, the kinds of task, the log, the account and the settings. The Rust
shell writes the node configuration, controls the daemon and reads the node's local API. The daemon
starts at session start and keeps an activated node running. Network addresses and the chain are
compiled in, separately for production and development.

Earnings: the network pays the key of the computer on the chain. The node sends them to the wallet chosen by
the owner, whose address the shell writes in `payout-address`; the owner can also ask for a transfer in the
window. A browser wallet gives its address through a page of the website (`/application/portefeuille`), which
needs no account and calls no API.

Updates: a signed manifest per channel, checked periodically. The installer is verified by size and
SHA-256, and installed only when the owner agrees and no computation is in progress.

Removal: the uninstaller asks the application to stop the service, unlink the account and delete its
data ([ADR 0019](../adr/0019-desktop-application.md)).
