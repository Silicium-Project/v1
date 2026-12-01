$script:VpnDns = @{
    Owner = 'SiliciumLabs.VpnDnsRelay/v1'
    TaskName = 'SiliciumLabs-VpnDnsRelay'
    InstallDirectory = Join-Path $env:ProgramFiles 'SiliciumLabs\VpnDnsRelay'
    BinaryName = 'vpn-dns-relay.exe'
    BinaryPath = Join-Path (Join-Path $env:ProgramFiles 'SiliciumLabs\VpnDnsRelay') 'vpn-dns-relay.exe'
    MarkerName = 'install.owner'
    ListenAddress = '127.0.0.54:53'
    ListenIP = '127.0.0.54'
    TaskArguments = '--listen 127.0.0.54:53 --timeout 3s'
    Namespaces = @('dev.siliciumlabs.org', '.dev.siliciumlabs.org')
    NameServer = '127.0.0.54'
    PrivateName = 'dev.siliciumlabs.org'
    PrivateAddress = '10.77.0.1'
}

function Assert-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Run this script from an elevated PowerShell session.'
    }
}

function Get-NamespaceRules([object[]]$Rules, [string]$Namespace) {
    return @($Rules | Where-Object { @($_.Namespace) -contains $Namespace })
}

function Test-OwnedNamespaceRule($Rule, [string]$Namespace) {
    $servers = @($Rule.NameServers | ForEach-Object { [string]$_ })
    return ((@($Rule.Namespace) -contains $Namespace) -and
            ([string]$Rule.Comment -eq $script:VpnDns.Owner) -and
            ($servers.Count -eq 1) -and
            ($servers[0] -eq $script:VpnDns.NameServer))
}

function Get-TaskOrNull {
    return Get-ScheduledTask -TaskName $script:VpnDns.TaskName -ErrorAction SilentlyContinue
}

function Test-ManagedTask($Task) {
    if ($null -eq $Task -or [string]$Task.Description -ne $script:VpnDns.Owner) { return $false }
    $actions = @($Task.Actions)
    if ($actions.Count -ne 1) { return $false }
    $exe = [Environment]::ExpandEnvironmentVariables([string]$actions[0].Execute)
    try { $exe = [IO.Path]::GetFullPath($exe) } catch { return $false }
    $expectedExe = [IO.Path]::GetFullPath($script:VpnDns.BinaryPath)
    if (-not [string]::Equals($exe, $expectedExe, [StringComparison]::OrdinalIgnoreCase)) { return $false }
    if ([string]$actions[0].Arguments -ne $script:VpnDns.TaskArguments) { return $false }
    if ([string]$Task.Principal.UserId -notin @('SYSTEM', 'NT AUTHORITY\SYSTEM', 'S-1-5-18')) { return $false }
    $bootTriggers = @($Task.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskBootTrigger' })
    return ($bootTriggers.Count -ge 1)
}

function Wait-TaskState([string]$State, [int]$TimeoutSeconds = 15) {
    $limit = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $task = Get-TaskOrNull
        if ($null -eq $task) { return $false }
        if ([string]$task.State -eq $State) { return $true }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $limit)
    return $false
}

function Test-RelayListening {
    $udp = @(Get-NetUDPEndpoint -LocalAddress $script:VpnDns.ListenIP -LocalPort 53 -ErrorAction SilentlyContinue)
    $tcp = @(Get-NetTCPConnection -LocalAddress $script:VpnDns.ListenIP -LocalPort 53 -State Listen -ErrorAction SilentlyContinue)
    return ($udp.Count -gt 0 -and $tcp.Count -gt 0)
}

function Remove-ManagedRule($Rule, [string]$Namespace) {
    if (-not (Test-OwnedNamespaceRule $Rule $Namespace)) {
        throw "Refusing to remove a changed NRPT rule for $Namespace."
    }
    Remove-DnsClientNrptRule -Name $Rule.Name -Force -ErrorAction Stop
}

function Wait-RelayStopped([int]$TimeoutSeconds = 15) {
    $limit = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $udp = @(Get-NetUDPEndpoint -LocalAddress $script:VpnDns.ListenIP -LocalPort 53 -ErrorAction SilentlyContinue)
        $tcp = @(Get-NetTCPConnection -LocalAddress $script:VpnDns.ListenIP -LocalPort 53 -State Listen -ErrorAction SilentlyContinue)
        if ($udp.Count -eq 0 -and $tcp.Count -eq 0) { return $true }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $limit)
    return $false
}
