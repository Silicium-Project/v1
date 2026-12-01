# Windows loopback DNS relay

Windows NRPT rules cannot specify a DNS server port. This relay listens on `127.0.0.54:53` over UDP and TCP, then forwards every request over TCP to the fixed VPN resolver `10.77.0.1:8443`. It has no upstream override. The resolver serves the private `dev.siliciumlabs.org` zone and refuses other domains.

## Build and install

Build a Windows binary with Go 1.24 at the `infra/vpn` bundle root:

```powershell
$env:GOOS = 'windows'
$env:GOARCH = 'amd64' # use arm64 for Windows on ARM
Set-Location .\windows
go build -trimpath -o ..\dns-relay.exe .
Set-Location ..
```

Connect the WireGuard VPN first, then open PowerShell as Administrator at the bundle root and run. The installer checks the private answer before adding NRPT rules:

```powershell
.\windows\install.ps1 -BinaryPath .\dns-relay.exe
```

The installer checks for conflicting NRPT rules and scheduled tasks before changing anything. It installs the binary under `%ProgramFiles%\SiliciumLabs\VpnDnsRelay`, creates a SYSTEM startup task, starts the relay, then adds only these local NRPT rules:

- `dev.siliciumlabs.org` → `127.0.0.54`
- `.dev.siliciumlabs.org` → `127.0.0.54`

It does not edit hosts, change adapter or global DNS settings, alter WireGuard keys, or add web authentication. Installation is idempotent. If a step fails, the installer removes only rules and task state it created in that attempt and restores the previous owned files/task state.

Connect the WireGuard VPN and verify the private address:

```powershell
Resolve-DnsName dev.siliciumlabs.org -Server 127.0.0.54 -DnsOnly
Get-DnsClientNrptRule | Where-Object Comment -eq 'SiliciumLabs.VpnDnsRelay/v1' | Format-List Namespace,NameServers
```

## Remove

Run from an elevated PowerShell session in this directory:

```powershell
.\windows\uninstall.ps1
```

Removal only deletes rules carrying this installer's ownership marker and the relay's exact loopback server. If a rule or task has changed or conflicts with another configuration, removal stops and leaves it in place.

## CLI and verification

The listener address can be changed for local testing, but it must be an IP loopback address. The upstream is fixed in source and the timeout is finite:

```powershell
.\dns-relay.exe --listen 127.0.0.54:1054 --timeout 3s
```

Go tests cover UDP and TCP clients relayed through TCP upstream, multiple DNS-over-TCP requests, deadlines and closed connections, loopback-only binding, and the concurrency cap. Windows PowerShell installation and live NRPT resolution still need a Windows host for runtime qualification.

Microsoft references: [Add-DnsClientNrptRule](https://learn.microsoft.com/en-us/powershell/module/dnsclient/add-dnsclientnrptrule), [Register-ScheduledTask](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/register-scheduledtask), and [Name Resolution Policy Table namespaces](https://learn.microsoft.com/en-us/windows-server/networking/dns/name-resolution-policy-table).
