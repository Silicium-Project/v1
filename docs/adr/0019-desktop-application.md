# ADR 0019 — The desktop application: earnings, choices and removal

**Status**: accepted (requested by the maintainer), implemented in `v1-desktop`, `v1-web` (`src/desktop`) and
`v1-network`. Extends ADR 0015.

## Context

The application showed everything on one page. A person could start a node without knowing where the earnings went,
could not choose the kinds of task, received updates without being asked, and left files, a service and a linked
account behind after an uninstallation.

## Decision

**Earnings stay on the key of the computer until the owner moves them.** The network already pays that key on the
chain. The application reads the balance there and transfers it to the wallet the owner entered.

- A computer starts for the first time only once an account is linked or a wallet is entered.
- The words are exact: *Earned* is settled on the chain, *In reserve* is the part the chain holds back and may take
  (ADR 0010), *Available* is what can leave now. No amount is announced as paid before the chain says so.
- A transfer asked from the window is one instruction, written by the shell. The key never leaves that process, and the
  interface only gives a destination. A normal transfer leaves the minimum Solana asks of an account.
- A transfer without an answer is shown as *not confirmed yet*, never as failed: sending again could pay twice.

**Then the node sends them on its own** (added in 1.1.30). A person who gave a wallet expects the money there, not on
a key they do not know.

- The shell writes the address in `payout-address`, and the node reads it again before each transfer
  (`[chain] payout_file`). An empty file means that the owner keeps the earnings on the computer. A change needs no
  restart, and it is written before the settings: the node never pays a wallet that was just replaced.
- Every 10 minutes the node sends what is above the minimum of the account, from 100,000 lamports, so that the fee
  (5,000 lamports) stays small. It writes the transfer in `payouts.json` before it sends it.
- The on-chain program and the ledger do not change: it is an ordinary transfer signed by the key of the node.

**A browser wallet can give the address** (added in 1.1.30). No extension runs in the window of the application, so a
page of the website asks the wallet and answers with a link `silicium://wallet`. Any website can open such a link: it
is accepted only with the random secret of a request made from the window, once and for ten minutes. The owner then
confirms the address in the application. The secret is in the fragment of the page address, which a browser does not
send to the server.

**The history belongs to the node.** The ledger forgets a job seven days after it expires, so the node writes the end
of each of its tasks in `work-log.json`, with its totals. The application only reads that file, also when the node is
stopped.

**Every kind of task can be refused**, not only those with an AI model. The choice is kept by the shell and written
in the node configuration as `workloads_disabled`; both formats of a kind are refused together. A choice file that
cannot be read stops the start: a refused kind never comes back on its own.

**An update waits for the owner.** The download and the checks are automatic. The installation is not: the owner
confirms, now or after the current task.

**Removal leaves nothing, except money.** The uninstallers run the application with `--erase`. It stops the service,
removes the start with the session, unlinks the computer from the account and deletes the data. When the key still
holds earnings, or when the chain does not answer, Windows asks; a Linux package manager cannot ask, so the key file
alone is kept and its path is shown. An update or an upgrade erases nothing.

**The interface has no power of its own.** It calls a closed list of commands. It names a page to open in the browser,
never an address. Errors are codes; no path and no secret is returned.

## Consequences

- Installing again starts without an account: a new link code is needed. A key kept for its earnings is found again.
- The AppImage has no uninstaller: the owner uses *Remove everything* in the settings before deleting the file.
- If the website cannot be reached during the removal, the computer stays in the list of machines on the site until
  the owner removes it there. Nothing of the account is left on the computer.

## Rejected

- **Paying the owner's wallet directly at each settlement**: it needs a change of the on-chain program and
  of the ledger, for every node.
- **Signing in with the account in the application**: a link code gives the same result without a password or a
  session on the computer.
- **Submitting a computation from the application**: it would need the requester's wallet there. The page opens the
  website on the right kind of task instead.
