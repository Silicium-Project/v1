[CmdletBinding()]
param(
    [string]$BinaryPath = (Join-Path $PSScriptRoot 'dns-relay.exe')
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'common.ps1')
Assert-Administrator

if (-not (Test-Path -LiteralPath $BinaryPath -PathType Leaf)) {
    throw "Relay binary not found: $BinaryPath. Build or copy dns-relay.exe beside this script first."
}
$sourcePath = [IO.Path]::GetFullPath((Resolve-Path -LiteralPath $BinaryPath).Path)
$installDir = $script:VpnDns.InstallDirectory
$targetPath = $script:VpnDns.BinaryPath
$markerPath = Join-Path $installDir $script:VpnDns.MarkerName
$directoryExisted = Test-Path -LiteralPath $installDir -PathType Container
$markerExisted = Test-Path -LiteralPath $markerPath -PathType Leaf
if ($directoryExisted) {
    if (-not $markerExisted -or [IO.File]::ReadAllText($markerPath) -ne $script:VpnDns.Owner) {
        throw "Install directory already exists and is not owned by this installer: $installDir"
    }
}

$existingRules = @(Get-DnsClientNrptRule -ErrorAction Stop)
$rulesToAdd = @()
foreach ($namespace in $script:VpnDns.Namespaces) {
    $matches = @(Get-NamespaceRules $existingRules $namespace)
    if ($matches.Count -gt 1) {
        throw "Multiple NRPT rules match $namespace; no changes made."
    }
    if ($matches.Count -eq 1) {
        if (-not (Test-OwnedNamespaceRule $matches[0] $namespace)) {
            throw "An unrelated NRPT rule already uses $namespace; no changes made."
        }
    } else {
        $rulesToAdd += $namespace
    }
}

$previousTask = Get-TaskOrNull
if ($null -ne $previousTask -and -not (Test-ManagedTask $previousTask)) {
    throw "Scheduled task name is already in use by a different task; no changes made."
}
$taskWasRunning = ($null -ne $previousTask -and [string]$previousTask.State -eq 'Running')
$binaryExisted = Test-Path -LiteralPath $targetPath -PathType Leaf
$oldBinary = if ($binaryExisted) { [IO.File]::ReadAllBytes($targetPath) } else { $null }
$oldMarker = if ($markerExisted) { [IO.File]::ReadAllBytes($markerPath) } else { $null }
$createdDirectory = $false
$createdTask = $false
$addedRules = @()

try {
    if (-not $directoryExisted) {
        New-Item -ItemType Directory -Path $installDir -Force | Out-Null
        $createdDirectory = $true
    }
    if ($taskWasRunning) {
        Stop-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction Stop
        if (-not (Wait-TaskState 'Ready')) { throw 'Existing relay task did not stop in time.' }
    }

    if (-not [string]::Equals($sourcePath, $targetPath, [StringComparison]::OrdinalIgnoreCase)) {
        Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Force
    }
    [IO.File]::WriteAllText($markerPath, $script:VpnDns.Owner, [Text.UTF8Encoding]::new($false))

    if ($null -eq $previousTask) {
        $action = New-ScheduledTaskAction -Execute $targetPath -Argument $script:VpnDns.TaskArguments -WorkingDirectory $installDir
        $trigger = New-ScheduledTaskTrigger -AtStartup
        $principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
        Register-ScheduledTask -TaskName $script:VpnDns.TaskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description $script:VpnDns.Owner -ErrorAction Stop | Out-Null
        $createdTask = $true
    }

    Start-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction Stop
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    $ready = $false
    do {
        $task = Get-TaskOrNull
        if ($null -ne $task -and [string]$task.State -eq 'Running' -and (Test-RelayListening)) {
            $ready = $true
            break
        }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $deadline)
    if (-not $ready) { throw 'Relay task did not start both loopback DNS listeners.' }

    $directAnswer = @(Resolve-DnsName -Server $script:VpnDns.ListenIP -Name $script:VpnDns.PrivateName -Type A -DnsOnly -NoHostsFile -ErrorAction Stop)
    $hasDirectAnswer = @($directAnswer | Where-Object { [string]$_.IPAddress -eq $script:VpnDns.PrivateAddress }).Count -gt 0
    if (-not $hasDirectAnswer) {
        throw 'The private DNS upstream did not return 10.77.0.1; NRPT rules were not added.'
    }

    foreach ($namespace in $rulesToAdd) {
        $rule = Add-DnsClientNrptRule -Namespace $namespace -NameServers $script:VpnDns.NameServer -Comment $script:VpnDns.Owner -PassThru -ErrorAction Stop
        if ($null -eq $rule) { throw "Windows did not return the NRPT rule created for $namespace." }
        $addedRules += [pscustomobject]@{ Namespace = $namespace; Name = [string]$rule.Name }
        $current = @(Get-NamespaceRules @(Get-DnsClientNrptRule -ErrorAction Stop) $namespace)
        if ($current.Count -ne 1 -or -not (Test-OwnedNamespaceRule $current[0] $namespace)) {
            throw "Could not verify the NRPT rule for $namespace."
        }
    }

    Clear-DnsClientCache
    $configuredAnswer = @(Resolve-DnsName -Name $script:VpnDns.PrivateName -Type A -DnsOnly -NoHostsFile -ErrorAction Stop)
    $hasConfiguredAnswer = @($configuredAnswer | Where-Object { [string]$_.IPAddress -eq $script:VpnDns.PrivateAddress }).Count -gt 0
    if (-not $hasConfiguredAnswer) {
        throw 'Normal Windows DNS resolution did not return the private address.'
    }

    Write-Output 'Installed and verified the loopback relay and exact private-domain NRPT rules.'
}
catch {
    $installError = $_
    foreach ($entry in $addedRules) {
        $currentRules = @(Get-DnsClientNrptRule -ErrorAction SilentlyContinue | Where-Object { [string]$_.Name -eq $entry.Name })
        if ($currentRules.Count -eq 1 -and (Test-OwnedNamespaceRule $currentRules[0] $entry.Namespace)) {
            Remove-DnsClientNrptRule -Name $entry.Name -Force -ErrorAction SilentlyContinue
        }
    }
    if ($createdTask) {
        Stop-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction SilentlyContinue
        [void](Wait-TaskState 'Ready')
        Unregister-ScheduledTask -TaskName $script:VpnDns.TaskName -Confirm:$false -ErrorAction SilentlyContinue
    } elseif ($null -ne $previousTask) {
        $currentTask = Get-TaskOrNull
        if ($null -ne $currentTask -and [string]$currentTask.State -eq 'Running') {
            Stop-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction SilentlyContinue
            [void](Wait-TaskState 'Ready')
        }
    }
    [void](Wait-RelayStopped)
    if ($binaryExisted) {
        [IO.File]::WriteAllBytes($targetPath, $oldBinary)
    } elseif (Test-Path -LiteralPath $targetPath) {
        [IO.File]::Delete($targetPath)
    }
    if ($markerExisted) {
        [IO.File]::WriteAllBytes($markerPath, $oldMarker)
    } elseif (Test-Path -LiteralPath $markerPath) {
        [IO.File]::Delete($markerPath)
    }
    if (-not $createdTask -and $taskWasRunning -and $null -ne $previousTask) {
        Start-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction SilentlyContinue
    }
    if ($createdDirectory -and (Test-Path -LiteralPath $installDir)) {
        $remaining = @(Get-ChildItem -LiteralPath $installDir -Force -ErrorAction SilentlyContinue)
        if ($remaining.Count -eq 0) { Remove-Item -LiteralPath $installDir -Force -ErrorAction SilentlyContinue }
    }
    throw $installError
}
