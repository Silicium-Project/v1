# Keys and signatures

## One seed, several keys

A node stores a 32-byte seed. Each purpose derives its own key from it (HKDF-SHA256): the network
identity and the ledger identity are independent. The **ledger key is also the key that earns**:
rewards are paid to the public keys of the claimant and the approvers. The fee payer of a chain node is
a separate key file.

The desktop application transfers these earnings to the wallet its owner chose. It signs a single
instruction, a transfer, inside the shell; the interface gives a destination and never sees the key.

## Signature domains

The signed message is `domain || 0x00 || message`, so a signature of one kind is never valid for
another. Verification is strict (weak keys and malleable signatures are refused).

## Key files

`node.seed` is created once, never overwritten, with mode 0600 on Unix, where a file readable by
others is refused. Keep the data folder reserved to the node user.

Secrets are erased from memory when dropped, hidden from logs, and tokens are compared in constant
time.

## Other keys

| Key | Where it lives |
|---|---|
| requester wallet | the user's wallet; never seen by the website or the API |
| temporary key of a fast chat session | the browser's local storage, on the user's device. It holds only the SOL moved to the session, and it is erased when that SOL is back in the wallet, at least 30 days after the last job expires |
| release manifest signing key (OpenPGP) | outside the repositories; its public part is pinned in the application |
| code signing certificate | CI environment secret |
