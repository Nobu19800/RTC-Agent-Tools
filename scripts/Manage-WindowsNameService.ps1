param(
    [Parameter(Mandatory=$true)][ValidateSet('Start','Stop')][string]$Action
)
$ErrorActionPreference = 'Stop'
$config = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'runtime-settings.json') | ConvertFrom-Json
if ($config.runtimeMode -ne 'windows-native-v2' -or $config.nameserver -notmatch '^(localhost|127\.0\.0\.1):([0-9]+)$') {
    throw 'Expected a Windows-native deployment with a loopback NameService.'
}
$port = [int]$Matches[2]
if ($port -eq 2809) { throw 'Use an approved dedicated port other than the shared default 2809.' }
$launcher = Join-Path $PSScriptRoot 'Start-OwnedRtc.ps1'
$probe = Join-Path $PSScriptRoot 'check_naming.py'
$recordPath = Join-Path $config.processDirectory 'nameserver-pid.json'
$diagnostics = Join-Path $config.logDirectory 'dedicated-nameservice-probe.log'

function Assert-OwnedListener {
    & powershell.exe -NoProfile -File $launcher -Mode OwnsPort -Node nameserver -Port $port
    if ($LASTEXITCODE -ne 0) { throw 'Recorded process does not own the listener.' }
    $record = Get-Content -Raw -Encoding UTF8 -LiteralPath $recordPath | ConvertFrom-Json
    if (!(Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort $port -OwningProcess $record.pid -ErrorAction SilentlyContinue)) {
        throw 'The recorded process has no matching IPv4 loopback listener.'
    }
}

New-Item -ItemType Directory -Force -Path $config.logDirectory | Out-Null
if ($Action -eq 'Start') {
    if (!(Test-Path -LiteralPath $recordPath)) {
        if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
            throw "Port $port already has a listener. Check its owner before proceeding."
        }
        & powershell.exe -NoProfile -File $launcher -Mode Start -Node nameserver
        if ($LASTEXITCODE -ne 0) { throw 'Dedicated NameService failed to start.' }
    }
    for ($attempt = 0; $attempt -lt 10; $attempt++) {
        & $config.python $probe $config.nameserver --probe-root 2>$diagnostics | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Assert-OwnedListener
            Write-Output "Dedicated NameService ready at $($config.nameserver)."
            return
        }
        Start-Sleep -Milliseconds 400
    }
    throw "NameService root probe failed. Inspect $diagnostics and the process log."
}

if (!(Test-Path -LiteralPath $recordPath)) { throw 'No ownership record for this dedicated NameService.' }
Assert-OwnedListener
foreach ($node in $config.nodes) {
    if (Test-Path -LiteralPath (Join-Path $config.processDirectory ($node.id + '-pid.json'))) {
        throw "Stop and verify RTC $($node.id) before stopping NameService."
    }
    & $config.python $probe $config.nameserver --binding-ior $config.context ($node.instance + '.rtc') 2>$diagnostics | Out-Null
    if ($LASTEXITCODE -ne 1 -or (Get-Item -LiteralPath $diagnostics).Length -gt 0) {
        throw "Could not confirm that $($node.instance) is unregistered. See $diagnostics."
    }
}
Assert-OwnedListener
& powershell.exe -NoProfile -File $launcher -Mode Cleanup -Node nameserver -KeepRecord
if ($LASTEXITCODE -ne 0) { throw 'Could not stop the recorded NameService process.' }
if (Get-NetTCPConnection -State Listen -LocalAddress 127.0.0.1 -LocalPort $port -ErrorAction SilentlyContinue) {
    throw "A listener still owns loopback port $port. Keep the ownership record and inspect."
}
Remove-Item -LiteralPath $recordPath
Write-Output "Dedicated NameService stopped at $($config.nameserver)."
