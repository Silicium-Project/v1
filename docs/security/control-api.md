# Node control API and daemon

## Node control API (`sil-control-api`)

HTTP on `127.0.0.1:8750` by default. A token file is mandatory when it listens on another address. At
first start the node writes a random token with the `read` and `submit` rights (mode 0600 on Unix).

`/health` and `/v1/openapi.json` describe the service; the other routes need
`Authorization: Bearer <token>`. Read routes give jobs, results, peers, quorum and worker state;
submit routes accept content, events and settlements. The authoritative list is
`GET /v1/openapi.json`. Requests and wrong tokens are rate limited.

## Daemon (desktop)

`sil-daemon` keeps the node running when the window is closed. It has its own loopback port and its
own random token, written in `daemon.token` in the data folder; the application reads it to start,
stop or quit.
