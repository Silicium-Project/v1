# License: choice, what it allows, dependency check

**Status: accepted by the team (2026-12-17); one dependency notice remains (see To do).** The license file is `LICENSE` at the root of `v1`.

## Choice: MIT

Silicium is released under the **MIT license**. The Rust workspace manifests already declared `license = "MIT"`; the
`LICENSE` file now says so.

### What it allows someone who wants to reuse the code

- **Use** it, for any purpose, including commercial.
- **Copy, modify, merge, publish, distribute** it.
- **Sublicense and sell** it, or ship it inside a closed-source commercial product, without publishing their changes.

### What it requires and what it does not give

- **Requires** one thing: keep the copyright notice and the license text in all copies or substantial portions.
- **No warranty and no liability**: the software is provided "as is".
- **No patent grant**: MIT is silent on patents. Apache-2.0 grants them explicitly; MIT does not.
- **No trademark grant**: the name and logo are not covered.

### Why MIT and not another

| Option | Why not |
|---|---|
| Apache-2.0 | The serious alternative: explicit patent grant, but longer, and it asks for a `NOTICE` file. The repositories declare MIT already, and the patent protection matters little for a student project. Can be revisited. |
| GPL / AGPL | Copyleft would force reusers to publish their changes. It lowers reuse by companies, and the guide asks what the choice allows in a commercial product. AGPL targets network services like this one, but would deter exactly the contributors we look for. |
| No license | Not an option: without a license nobody has the legal right to reuse the code. |

Trade-off accepted: with MIT, a company can take the code and keep its changes private. The project values easy
reuse over forcing contributions back.

## Dependency compatibility check

Done on 2026-12-17 with what each ecosystem provides. All licenses found are permissive, or weak copyleft limited to
the dependency itself, so they are compatible with a MIT project.

| Repository | Method | Result |
|---|---|---|
| `v1-network` (Rust) | `cargo deny check licenses` in CI, allow-list: MIT, Apache-2.0, Apache-2.0 WITH LLVM-exception, BSD-2/3-Clause, ISC, Unicode-3.0, Zlib, MPL-2.0, CDLA-Permissive-2.0 | passes |
| `v1-chain` (Rust, Solana) | licenses read from `cargo metadata`, 5 manifests (177 to 920 external packages each) | no problem found. `solana-config-interface` declares its license by file: Apache-2.0 |
| `v1-desktop` (Rust, Tauri) | same, 561 external packages | no problem found |
| `v1-api` (Go) | LICENSE file of each of the 26 modules | 20 BSD, 3 MIT, 1 Apache-2.0, 1 MPL-2.0 |
| `v1-web` (npm) | `license` field of the 176 installed packages | 126 MIT, 14 BSD-3-Clause, 11 Apache-2.0, 9 ISC, 5 BlueOak-1.0.0, 3 OFL-1.1 (fonts), 2 BSD-2-Clause, 1 MIT OR Apache-2.0, 2 to examine |

Points to know:

- **`GPL` and `LGPL` appear in Rust metadata** (`ittapi`, `r-efi`) only as `OR` alternatives next to a permissive license
  (`BSD-3-Clause`, `MIT`, `Apache-2.0`). We take the permissive one, so no copyleft applies.
- **MPL-2.0** (one Go module, and allowed in the Rust list): copyleft limited to the files of that module. Using it
  unmodified in a MIT project is fine; if we modify those files, those files stay MPL.
- **`rpc-websockets` 9.3.9 is LGPL-3.0-only** (npm, pulled by `@solana/web3.js` in `v1-web`). **Confirmed on a fresh
  build (2026-12-17, source map): its browser build `dist/index.browser.mjs` is bundled in the shipped JavaScript.**
  LGPL lets a project under another license use the library, on two conditions: the LGPL text and notice are
  shipped, and a user can replace the library with a modified version. The first is a missing file today; the second
  holds only while the web source stays available to users (it is private today). Options: ship the notice and keep
  the web source and build instructions available, or move to `@solana/kit`, which does not use `rpc-websockets`.
- **`text-encoding-utf-8` 1.0.2 has no `license` field** in its `package.json`. Its `LICENSE.md` file is present and
  names a permissive license (Unlicense or Apache-2.0).
- Not covered: transitive native libraries linked by Rust crates, and fonts and images bundled in the web app beyond
  the three OFL-1.1 font packages.

## Who owns what is published

Settled on 2026-12-17, as reported by the team lead:

- The three members agree that the holder written in `LICENSE` is "Silicium contributors".
- The school does not hold rights on the code produced for the project.
- Contributions are accepted under the same license (a contributor who submits code agrees it is MIT). No
  contributor agreement (CLA) for now.
- Each component repository gets the same `LICENSE` file when it is opened. Today only `v1` has one.

Both statements are verbal; keep a written trace (message from the other members and from the school) in case
someone asks for evidence.

## To do

1. Ship the LGPL-3.0 notice for `rpc-websockets` with the web app (third-party licenses page), or replace
   `@solana/web3.js` by `@solana/kit`.
2. Keep a written trace of the members' and the school's answers on ownership.
3. Add `LICENSE` to each component when it becomes public; add a `license` field to `v1-web/package.json` and
   `v1-api`.
