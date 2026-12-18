# Website and desktop application

## Website (`v1-web`, Vue and Vite)

Public pages, network status, downloads, submission and job pages. The wallet signs the job spec, the
deposit and the publication event; the page needs a linked wallet and checks that the connected wallet
is that one before any deposit.

Chat jobs can use a **session**: the wallet funds a temporary key kept in the browser session, which
then signs and deposits without prompts.

The escrow program and RPC are set at build time (`VITE_ESCROW_PROGRAM`, `VITE_SOLANA_RPC`), devnet by
default.

## Desktop (`v1-desktop`, Tauri)

The window shows a build of the website; the Rust shell writes the node configuration, controls the
daemon and reads the node's local API. The daemon starts at session start and keeps an activated node
running. Network addresses and the chain are compiled in, separately for production and development.

Updates: a signed manifest per channel, checked periodically; the installer is verified by size and
SHA-256 and installed only when no computation is in progress.
