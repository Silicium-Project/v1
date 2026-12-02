[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Assert-Administrator

$installDir = $script:VpnDns.InstallDirectory
$binaryPath = $script:VpnDns.BinaryPath
$markerPath = Join-Path $installDir $script:VpnDns.MarkerName
if (-not (Test-Path -LiteralPath $markerPath -PathType Leaf) -or
    [IO.File]::ReadAllText($markerPath) -ne $script:VpnDns.Owner) {
    throw "No owned relay installation was found at $installDir."
}

$rules = @(Get-DnsClientNrptRule -ErrorAction Stop)
$rulesToRemove = @()
foreach ($namespace in $script:VpnDns.Namespaces) {
    $matches = @(Get-NamespaceRules $rules $namespace)
    if ($matches.Count -gt 1) { throw "Multiple NRPT rules match $namespace; no changes made." }
    if ($matches.Count -eq 1) {
        if (-not (Test-OwnedNamespaceRule $matches[0] $namespace)) {
            throw "An unrelated NRPT rule now uses $namespace; no changes made."
        }
        $rulesToRemove += [pscustomobject]@{ Namespace = $namespace; Name = [string]$matches[0].Name }
    }
}

$task = Get-TaskOrNull
if ($null -ne $task -and -not (Test-ManagedTask $task)) {
    throw 'The scheduled task has changed or is owned by someone else; no changes made.'
}
$taskWasRunning = ($null -ne $task -and [string]$task.State -eq 'Running')
$taskXml = if ($null -ne $task) { Export-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction Stop } else { $null }
$binaryExisted = Test-Path -LiteralPath $binaryPath -PathType Leaf
$oldBinary = if ($binaryExisted) { [IO.File]::ReadAllBytes($binaryPath) } else { $null }
$oldMarker = [IO.File]::ReadAllBytes($markerPath)
$removedRules = @()
$taskRemoved = $false

try {
    if ($taskWasRunning) {
        Stop-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction Stop
        if (-not (Wait-TaskState 'Ready')) { throw 'Relay task did not stop in time.' }
    }
    [void](Wait-RelayStopped)
    foreach ($entry in $rulesToRemove) {
        $current = @(Get-DnsClientNrptRule -ErrorAction Stop | Where-Object { [string]$_.Name -eq $entry.Name })
        if ($current.Count -ne 1) { throw "NRPT rule changed while uninstalling $($entry.Namespace)." }
        Remove-ManagedRule $current[0] $entry.Namespace
        $removedRules += $entry.Namespace
    }
    if ($null -ne $task) {
        Unregister-ScheduledTask -TaskName $script:VpnDns.TaskName -Confirm:$false -ErrorAction Stop
        $taskRemoved = $true
    }
    if (Test-Path -LiteralPath $binaryPath) { [IO.File]::Delete($binaryPath) }
    [IO.File]::Delete($markerPath)
    $remaining = @(Get-ChildItem -LiteralPath $installDir -Force -ErrorAction SilentlyContinue)
    if ($remaining.Count -eq 0) { Remove-Item -LiteralPath $installDir -Force }
    Write-Output 'Removed the owned relay task, exact private-domain NRPT rules, and installed files.'
}
catch {
    $uninstallError = $_
    if (-not (Test-Path -LiteralPath $installDir)) { New-Item -ItemType Directory -Path $installDir -Force | Out-Null }
    if ($binaryExisted) { [IO.File]::WriteAllBytes($binaryPath, $oldBinary) }
    if (-not (Test-Path -LiteralPath $markerPath)) { [IO.File]::WriteAllBytes($markerPath, $oldMarker) }
    foreach ($namespace in $removedRules) {
        $current = @(Get-NamespaceRules @(Get-DnsClientNrptRule -ErrorAction SilentlyContinue) $namespace)
        if ($current.Count -eq 0) {
            Add-DnsClientNrptRule -Namespace $namespace -NameServers $script:VpnDns.NameServer -Comment $script:VpnDns.Owner -ErrorAction SilentlyContinue | Out-Null
        }
    }
    if ($taskRemoved -and $null -ne (Get-TaskOrNull)) {
        # The task already exists; leave it intact rather than replacing concurrent changes.
    } elseif ($taskRemoved) {
        Register-ScheduledTask -TaskName $script:VpnDns.TaskName -Xml $taskXml -ErrorAction SilentlyContinue | Out-Null
    }
    if ($taskWasRunning -and $null -ne (Get-TaskOrNull)) {
        Start-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction SilentlyContinue
    }
    throw $uninstallError
}
