param(
    [Parameter(Mandatory)][ValidateSet('Start','Stop')][string]$Action,
    [string]$Distro,
    [string]$WindowsOpenRtm = $env:CONVEYOR_WINDOWS_OPENRTM,
    [string]$WindowsPython = 'python.exe'
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$work = Join-Path $repo 'work/conveyor-design'
$state = Join-Path $work '.live-conveyor'
$active = Join-Path $state 'active.txt'

function Signal-Run([string]$Name) {
    [IO.File]::WriteAllText((Join-Path $run $Name), '')
}

if ($Action -eq 'Stop') {
    if (!(Test-Path -LiteralPath $active)) { Write-Output 'No managed conveyor run.'; return }
    $token = (Get-Content -LiteralPath $active -Raw).Trim()
    if ($token -notmatch '^[0-9a-f]{32}$') { throw 'Invalid or incomplete run ID.' }
    $run = Join-Path $state $token
    Signal-Run 'stop'
    $deadline = [DateTime]::UtcNow.AddSeconds(265)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (Test-Path "$run/stopped") { Write-Output "Stopped. Logs and any results: $run"; return }
        if (Test-Path "$run/shutdown-error") { throw "Shutdown incomplete. See $run." }
        Start-Sleep -Milliseconds 250
    }
    throw "Timed out waiting for the supervisor. See $run."
}

if (!$WindowsOpenRtm) {
    $installed = Join-Path $env:LOCALAPPDATA 'Temp/n10interop-230cc1c3-6935-4670-86e6-4825e392bf9e/OpenRTM-aist-Python-3ee2b0a0bf59285478cf9e507d8593f4a23108d4'
    $WindowsOpenRtm = if (Test-Path -LiteralPath $installed) { $installed } else {
        Join-Path (Split-Path $repo) 'OpenRTM-aist-Python'
    }
}
$WindowsOpenRtm = (Resolve-Path -LiteralPath $WindowsOpenRtm).Path
$orin = Join-Path $WindowsOpenRtm 'OpenRTM_aist/examples/ServiceTransport/ORiN2'
$backend = Join-Path $orin 'CaoBackend.py'
if (!(Test-Path $backend) -or !(Select-String -LiteralPath $backend -SimpleMatch 'Speed(-1, float(ratio))' -Quiet)) {
    throw 'Use -WindowsOpenRtm to select the verified Windows OpenRTM source with the CaoBackend numeric speed fix.'
}
$null = Get-Command $WindowsPython, wsl.exe, ssh.exe
$identity = Join-Path $env:USERPROFILE '.ssh/myagv_er_ed25519'
$knownHosts = Join-Path $work 'myagv-known-hosts'
foreach ($file in @($identity, $knownHosts, "$work/cobotta-pick-calibration.json", "$work/n10-work0-calibration-draft.json")) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing: $file" }
}
$null = New-Item -ItemType Directory -Force -Path $state
$token = [Guid]::NewGuid().ToString('N')
$run = Join-Path $state $token
$null = New-Item -ItemType Directory -Path $run
$lock = [IO.File]::Open($active, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
try {
    $bytes = [Text.Encoding]::ASCII.GetBytes($token)
    $lock.Write($bytes, 0, $bytes.Length)
} finally {
    $lock.Dispose()
}

function Quote-Path([string]$Value) { '"' + $Value + '"' }
function Launch($Program, $Arguments, $Name) {
    $redirect = @{
        RedirectStandardOutput = "$run/$Name.log"
        RedirectStandardError = "$run/$Name.err.log"
    }
    Start-Process -FilePath $Program -ArgumentList $Arguments -WindowStyle Hidden -PassThru @redirect
}
function Wait-Run($Description, [int]$Seconds, [scriptblock]$Condition) {
    $deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        if (& $Condition) { return }
        if (Test-Path "$run/stop") { throw 'Stop requested.' }
        foreach ($child in @($linux, $remote, $windows)) {
            if ($null -ne $child -and $child.HasExited) {
                throw "$Description failed. A runtime exited with $($child.ExitCode). See $run."
            }
        }
        Start-Sleep -Milliseconds 200
    }
    throw "$Description timed out. See $run."
}
function Encode-File($File) {
    [Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot $File)))
}

$ssh = @('-o','BatchMode=yes','-o','ConnectTimeout=5','-o','IdentitiesOnly=yes',
    '-o','StrictHostKeyChecking=yes','-o',(Quote-Path "UserKnownHostsFile=$knownHosts"),
    '-i',(Quote-Path $identity),'er@192.168.0.3')
$distribution = if ($Distro) { @('-d', $Distro) } else { @() }
$wslStartArgs = if ($Distro) { @('-d', (Quote-Path $Distro)) } else { @() }
$linux = $remote = $windows = $null
$failed = $null
try {
    Write-Output "Run directory: $run"
    $linuxPath = (& wsl.exe @distribution -e wslpath -u (Join-Path $PSScriptRoot 'live_conveyor_wsl.sh') | Select-Object -Last 1)
    if ($LASTEXITCODE -ne 0 -or !$linuxPath) { throw 'WSL script path resolution failed.' }
    $linux = Launch wsl.exe ($wslStartArgs + @('-e','bash',(Quote-Path $linuxPath),(Quote-Path $run))) 'wsl'
    Wait-Run 'NameService and viewer initialization' 75 { Test-Path "$run/hosts" }

    $shell64 = Encode-File 'live_conveyor_agv.sh'
    $guard64 = Encode-File 'live_conveyor_agv.py'
    $vpn64 = Encode-File 'live_conveyor_vpn.sh'
    $remote = Launch ssh.exe ($ssh + @("printf %s $shell64 | base64 -d | bash -s -- $token $guard64 $vpn64")) 'myagv'
    Wait-Run 'Stationary odometry' 60 { Select-String -LiteralPath "$run/myagv.log" -Pattern '^STATIONARY$' -Quiet }
    $vpn = Launch wsl.exe ($wslStartArgs + @('-e','ping','-I','10.203.77.1','-c','2','-W','3','10.203.77.2')) 'wireguard'
    if (!$vpn.WaitForExit(9000) -or $vpn.ExitCode -ne 0) { throw 'WireGuard connectivity check failed.' }
    Signal-Run 'ros-ready'

    if (Get-NetTCPConnection -LocalPort 36222 -State Listen -ErrorAction SilentlyContinue) {
        throw 'Windows CORBA port 36222 is already in use.'
    }
    $hosts = @(Get-Content "$run/hosts")
    $env:CONVEYOR_WSL_IP = $hosts[0]
    $env:CONVEYOR_WINDOWS_IP = $hosts[1]
    $env:CONVEYOR_NAMING_HOST = $hosts[2]
    $env:CONVEYOR_LIVE_MOTION_DIR = $run
    $env:CONVEYOR_LIVE_SYNC = '1'
    $env:CONVEYOR_ARM_ALLOW_MOTION = 'true'
    $env:CONVEYOR_ARM_BACKEND = 'cao'
    $env:RC8_HOST = '192.168.0.1'
    $env:CONVEYOR_SORT_ROUTINE = 'CobottaRectangularPick:run'
    $env:CONVEYOR_PICK_CALIBRATION = Join-Path $work 'cobotta-pick-calibration.json'
    $env:CONVEYOR_CAMERA_BACKEND = 'cao'
    $env:N10_W02_CAO_OPTION = 'Server=192.168.0.90'
    $env:CONVEYOR_INSPECTION_DETECTOR = 'N10PinkWorkpiece:inspect'
    $env:CONVEYOR_IMAGE_WORK0_CALIBRATION = Join-Path $work 'n10-work0-calibration-draft.json'
    $env:PYTHONPATH = (@("$run/idl",$PSScriptRoot,"$repo/examples/orin-image-service",
        $WindowsOpenRtm,"$WindowsOpenRtm/OpenRTM_aist","$WindowsOpenRtm/OpenRTM_aist/utils",
        "$WindowsOpenRtm/OpenRTM_aist/RTM_IDL",$orin,$env:PYTHONPATH) | Where-Object { $_ }) -join ';'
    $windows = Launch $WindowsPython @('-u',(Quote-Path "$PSScriptRoot/live_conveyor_rtc.py"),'windows') 'windows'
    Wait-Run 'RTC connection and Calc' 100 { Test-Path "$run/ready" }
    Write-Output 'Ready. Enter the work ID in Calc A2. To stop, use -Action Stop in another PowerShell.'
    while (!(Test-Path "$run/stop")) {
        if ($linux.HasExited -or $remote.HasExited -or $windows.HasExited) { throw "A runtime exited. See $run." }
        Start-Sleep -Milliseconds 250
    }
} catch {
    if (!(Test-Path "$run/stop")) { $failed = $_ }
} finally {
    Signal-Run 'stop'
    $managerEnded = $null -eq $linux
    if ($linux) {
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        while (!$linux.HasExited -and !(Test-Path "$run/manager-stopped") -and [DateTime]::UtcNow -lt $deadline) {
            Start-Sleep -Milliseconds 200
        }
        $managerEnded = $linux.HasExited -or (Test-Path "$run/manager-stopped")
    }
    $remoteEnded = $null -eq $remote
    if ($remote -and !$remote.HasExited) {
        $stopper = Launch ssh.exe ($ssh + @("touch /tmp/rtc-conveyor-$token.stop")) 'myagv-stop'
        $remoteEnded = $stopper.WaitForExit(8000) -and $stopper.ExitCode -eq 0 -and
            $remote.WaitForExit(25000) -and $remote.ExitCode -eq 0
    }
    Signal-Run 'stop-windows'
    $windowsEnded = !$windows -or $windows.WaitForExit(185000)
    Signal-Run 'release-wsl'
    $linuxEnded = !$linux -or $linux.WaitForExit(20000)
    if (Test-Path "$run/ready") {
        $windowsEnded = $windowsEnded -and $windows.ExitCode -eq 0
        $linuxEnded = $linuxEnded -and $linux.ExitCode -eq 0
        $remoteEnded = $remoteEnded -and $remote.ExitCode -eq 0
    }
    if ($managerEnded -and $remoteEnded -and $windowsEnded -and $linuxEnded) {
        Remove-Item -LiteralPath $active
        Signal-Run 'stopped'
    } else {
        Signal-Run 'shutdown-error'
        throw "Shutdown could not be fully verified. See $run."
    }
}
if ($failed) { throw $failed }
