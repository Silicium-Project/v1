# Backup

CI makes no backup. Run it from a workstation before a production deployment:

```bash
SIL_BACKUP_RECIPIENT=<GPG fingerprint> infra/vps/backup.sh user@host
```

It only reads on the server, streams the node identity, ledger, API database and configuration,
checks that the essential files are present, encrypts to a GPG public key, removes the clear copies
and writes `SHA256SUMS` in `~/silicium-backups`. Render work, content cache and embedding models are
excluded because they can be rebuilt.

Keep the private key away from the workstation. The script covers production only.

## Restore

There is no restore script. Stop the services, decrypt the archives, extract `node/` and `api/` into
`/var/lib/silicium` and the configuration into `/etc/silicium`, restore ownership to the `silicium`
user, then start the node and the API. Rehearse it before you need it.
