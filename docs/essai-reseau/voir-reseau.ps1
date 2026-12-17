# Affiche ce que le noeud dev de cette machine voit du réseau. Ne modifie rien, n'affiche aucun secret.
$ErrorActionPreference = 'Stop'
$node = Join-Path $env:APPDATA 'org.silicium.desktop.dev\node'
$exe = Join-Path $env:LOCALAPPDATA 'Silicium Dev\silicium-node.exe'
$vps = '213.32.68.67'

Write-Host "`n== Version du réseau dans le binaire installé"
$text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($exe))
$revs = [regex]::Matches($text, 'v1-network-[0-9a-f]+[\\/]([0-9a-f]{7})') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
if ($revs -contains 'fbb62a3') { Write-Host "OK : fbb62a3" } else { Write-Host "ANCIENNE : $($revs -join ', ') (attendu fbb62a3)" }

Write-Host "`n== Pairs connectés"
$line = Get-Content (Join-Path $node 'control.token') | Where-Object { $_ -and -not $_.StartsWith('#') } | Select-Object -First 1
$headers = @{ Authorization = 'Bearer ' + $line.Substring($line.IndexOf(':') + 1).Trim() }
try {
    $peers = @(Invoke-RestMethod 'http://127.0.0.1:8760/v1/peers' -Headers $headers -TimeoutSec 10 | ForEach-Object { $_ })
    if (-not $peers) { Write-Host 'aucun pair' }
    foreach ($p in $peers) {
        $name = $p.peer.Substring($p.peer.Length - 8)
        if (@($p.addrs) -match "/$vps/") { $name = "$name (VPS dev)" }
        Write-Host "- $name  joignabilité=$($p.reach)  vu il y a $([int]($p.seen_ms_ago / 1000)) s"
        foreach ($a in $p.addrs) { Write-Host "    $a" }
    }
} catch {
    Write-Host "Le noeud ne répond pas : activez ce PC dans Silicium Dev. ($($_.Exception.Message))"
}

Write-Host "`n== Pairs publics retenus"
$known = Join-Path $node 'known_peers.json'
if (Test-Path $known) { Get-Content $known -Raw } else { Write-Host 'aucun' }

Write-Host "`n== Derniers événements réseau du journal (heure UTC)"
Get-Content (Join-Path $node 'node.log') -Tail 20000 -Encoding UTF8 |
    ForEach-Object { $_ -replace '\x1b\[[0-9;]*m', '' } |
    Select-String 'serveur de relais|joignable|UPnP : port|perforation de NAT|nœud démarré' |
    Select-Object -Last 15 | ForEach-Object { $_.Line }
