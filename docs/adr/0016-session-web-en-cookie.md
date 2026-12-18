# ADR 0016 — Web session in an HttpOnly cookie

**Status**: implemented (`v1-api`, `v1-web`), deployed on dev on 2026-12-03.

## Context

The web app kept its bearer token in `sessionStorage`. Two problems:

- Any script running in the page could read the token. The strict Content-Security-Policy
  (`script-src 'self'`) was the only protection.
- The session ended with the tab. A link opened in a new tab was not signed in, and signing out in
  one tab did not reach the others.

The desktop app calls the API from another origin (`VITE_API_BASE`). There, a `SameSite=Strict`
cookie is not sent.

## Decision

1. **Web app: cookie.** At sign-in (e-mail or wallet), the web app sends `"session": "cookie"`. The
   API puts the token in the `__Host-sil_session` cookie (`HttpOnly`, `Secure`, `SameSite=Strict`,
   `Path=/`, no `Domain`) and leaves it out of the answer.
2. **Desktop app and scripts: bearer.** Without the `session` field the answer holds the token, sent
   back as `Authorization: Bearer`. CORS still never allows credentials.
3. **Cross-site requests.** `authed` takes the bearer header first, else the cookie. With the cookie,
   a request that changes state (`POST`, `PUT`, `DELETE`) sent by another site is refused
   (`403 cross_site`): `Sec-Fetch-Site` other than `same-origin`/`none`, or else an `Origin` that does
   not match `Host`. This check is on top of `SameSite=Strict`.
4. **End of session.** Sign-out and account deletion clear the cookie. Sign-out clears it even when
   the session had already ended.
5. **What the page keeps.** Only the e-mail and the expiry, in `localStorage`, for display. Every tab
   shares the session. A `storage` event makes the other tabs follow a sign-in or a sign-out, and a
   private page goes back to sign-in.
6. **Wallet.** The end of a session also disconnects the wallet from the site
   (`provider.disconnect()`), so that the next sign-in asks which account to use.

## Consequences

- An injected script can no longer read the session token.
- Users sign in again once after the deployment: the old `sessionStorage` token is dropped.
- The privacy page names the single cookie. It is strictly necessary, so no consent banner.
- Deployment order: the API first. An older API ignores the `session` field and returns the token in
  the answer, which the web app would then keep in `localStorage`.

## Unchanged

- Tokens are 256-bit random values. Only their SHA-256 is stored, for `SIL_API_SESSION_HOURS` hours.
- An account created with a wallet cannot unlink it before it has an e-mail and a password. The
  account page now explains this in a visible notice next to the disabled button.
