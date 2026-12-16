# API service (`v1-api`)

A Go service that serves the website and `/v1`, and talks to one node through its control API. It
never signs for a user. Routes and errors: [Use the account API](../user/use-the-api.md).

## Responsibilities

- accounts, sessions, wallet sign-in challenges bound to the domain;
- job terms: rewards, fragments and the verifier quorum from the verifiers online;
- forwarding signed events, and indexing "my jobs" for the signer's account only;
- linked machines and their signed telemetry;
- public network status and governance observation.

## Storage

SQLite: accounts, sessions (only token hashes), job index, devices. Job authority is the requester's
signature in the ledger, not this index.

## Sessions

The website uses an `HttpOnly`, `Secure`, `SameSite=Strict` cookie, and state-changing requests from
another site are refused ([ADR 0016](../adr/0016-session-web-en-cookie.md)). Other clients use a
bearer token.

## Configuration

`SIL_API_*` environment variables read at start: `ADDR`, `STORE`, `NODE_URL`, `NODE_TOKEN_FILE`,
`WEB_DIR`, `CORS_ORIGINS`, `CONNECT_SRC`, `SESSION_HOURS`, `ALLOW_REGISTRATION`, `PAYMENTS`,
`LOG_JSON`, `NETWORK_ID`, and the `GOVERNANCE_*` settings. The node token is read from its file.

## Limits

Rate limits are per client address (IPv6 addresses are grouped).
