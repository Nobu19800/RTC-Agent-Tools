param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Distribution,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Component
)
$ErrorActionPreference = 'Stop'
$logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $logs -ItemType Directory -Force | Out-Null
$wsl = Join-Path $env:SystemRoot 'System32\wsl.exe'
$startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$process = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = '"{0}" -d {1} -e bash ./wsl_rtc_process.sh start {2}' -f $wsl, $Distribution, $Component
    CurrentDirectory = $PSScriptRoot
    ProcessStartupInformation = $startup
}
if ($process.ReturnValue -ne 0) {
    throw "WSL launcher creation failed (Win32_Process.Create returned $($process.ReturnValue))."
}
