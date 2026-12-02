param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Distribution,
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Component
)
$ErrorActionPreference = 'Stop'
$logs = Join-Path $PSScriptRoot 'logs'
New-Item -Path $logs -ItemType Directory -Force | Out-Null
Start-Process -FilePath 'wsl.exe' -ArgumentList @(
    '-d', $Distribution, '-e', 'bash', './wsl_rtc_process.sh', 'start', $Component
) -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $logs "$Component-launch.out") `
  -RedirectStandardError (Join-Path $logs "$Component-launch.err")
