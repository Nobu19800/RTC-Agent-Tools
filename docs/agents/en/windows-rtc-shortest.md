# Shortest Windows-native RTC deployment

Use this for a single Windows host with an acyclic RTC graph, matching standard CORBA DataPorts, installed samples, and any new C++ RTCs.

1. From Visual Studio Developer PowerShell, run `python scripts/preflight_environment.py --windows-rtc-system --sample-exe "$exe" --output work/windows-preflight.json` using the actual sample paths. Repeat `--sample-exe` for each sample. Use `--windows-nameserver <host:port>` when the endpoint differs from `localhost:2809`. Pass `--builder-lib <dependency-directory>` when needed. Prepare the shared NameService first if needed. Use the [generation guide](generation.md) for version and hash validation of the dependency cache.
2. Adapt the [composition example](../../../examples/local-designer/windows-cpp-offset-composition.json) for Windows paths and the intended host, ports, and connections. Run `python scripts/make_session.py <composition.json> work/session-proposal.json --platform windows --language "C++"`. Follow the AGENTS.md gates for registration, readback, link presentation and approval. Use the permitted network route from the first Designer request when restrictions are known.
3. Fetch the approved design. Run `python scripts/generate_session_rtcs.py work/final-session.json` to produce and build the C++ skeleton. Use `${WORKSPACE_ROOT}/build/generated/<name>/build/src/Release/<name>Comp.exe` in deployment. If CMake cannot locate the OpenRTM SDK, pass `--cmake-prefix-path <SDK-path>`. Implement the approved behavior and rebuild.
4. Run `python scripts/generate_runtime_batches.py --platform windows --session work/final-session.json --output build/windows-system --host localhost --bind "OPENRTM_CPP_EXAMPLES_DIR=$sampleDir" --dll-dir "$rtmBin"`. Use the approved host label and actual Windows paths. Add `--interactive <ID>` when a visible input console is requested.
5. In `build/windows-system/scripts`, run `.\start_rtcs.bat`, `.\connect_ports.bat`, and `.\activate_rtcs.bat` in order. To stop, run `.\stop_rtcs.bat` directly while ConsoleIn is waiting for input.

Startup records PID, UTC start time, executable, and IOR. Stop waits about eight seconds for the binding to disappear after the normal CORBA exit request. It checks ownership again before cleaning up a remaining dedicated process and removes only a binding matching the saved IOR. Stop continues with other RTCs.

## Troubleshooting references

- Review `recommendedJavaHome` and `builderLibrary` in preflight for supported JDK installations, missing JARs, and cache verification. Set `JAVA_HOME` to the chosen JDK in Developer PowerShell.
- In `timings.json`, `builder_input_check` measures dependency and profile checks separately from Builder generation. Windows reuses cached JAR checksums when file metadata matches. The first run or a changed JAR reads the archive contents. Pass `--rehash-builder-inputs` for a full recheck.
- For hand-written batches, inspect `Connected to  <peer-port>` with `rtcat -ll`. Write C++ `rtc.conf` and component configuration using the Windows ANSI code page (`mbcs`). Use `ping -n 2 127.0.0.1 >nul` for a retry delay in a batch without stdin.
- Use the generated stop batch for a blocked ConsoleIn. Remove stale bindings only when their IOR matches the saved record. For received values see [Windows file input verification](openrtm-samples.md#windows-consolein-file-input).

## Prepare the agent's PowerShell

Use preflight to locate a supported JDK. Set the C++ toolchain and `JAVA_HOME` in the same PowerShell that runs generation. If each command gets a new shell, run environment setup and generation in the same script.

```powershell
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
Import-Module (Join-Path $vs 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
Get-Command cl, cmake

$report = Get-Content -Raw work/windows-preflight.json | ConvertFrom-Json
$jdk = ($report.checks | Where-Object name -eq 'Windows native RTC').detail.recommendedJavaHome
if (!$jdk) { throw 'No supported JDK found in the preflight report.' }
$env:JAVA_HOME = $jdk
& (Join-Path $env:JAVA_HOME 'bin\java.exe') -version
$builderLib = ($report.checks | Where-Object name -eq 'Windows native RTC').detail.builderLibrary.directory
if ($builderLib) { $env:CUIRTCBUILDER_LIB_DIR = $builderLib }
```

## Run batches from an agent

A launched RTC can keep the tool's output pipe open. Use an absolute batch path and `-WorkingDirectory`, and redirect stdout and stderr to separate files. Using the process working directory also handles paths with Japanese characters. The example starts the system; use the same pattern for other batches.

```powershell
$scripts = (Resolve-Path build/windows-system/scripts).Path
$batch = Join-Path $scripts 'start_rtcs.bat'
$logs = [IO.Path]::GetFullPath((Join-Path $scripts '..\logs'))
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$arguments = '/d /s /c ""{0}""' -f $batch
$job = Start-Process -FilePath $env:ComSpec -ArgumentList $arguments -WorkingDirectory $scripts -NoNewWindow -PassThru `
    -RedirectStandardOutput (Join-Path $logs 'agent-start.stdout.log') `
    -RedirectStandardError (Join-Path $logs 'agent-start.stderr.log')
if (!$job.WaitForExit(180000)) { throw 'Start batch is still running. Inspect its logs before retrying.' }
if ($job.ExitCode -ne 0) { throw "Start failed ($($job.ExitCode)). See $logs." }
```

## Recover from partial startup

A timed-out read-only process or IOR check is retried once. After failed startup, run `.\stop_rtcs.bat` from the same output directory. If the IOR file is missing, stop can recover it when the PID, UTC start time, executable, and listener port advertised by the binding prove ownership. Keep `logs/` and `runtime-state/` if ownership cannot be verified. Confirm process exit and unregistration before clearing any records.

Pass a new folder to `--output` on every generation, including after shutdown. Confirm ConsoleIn's input mode at approval time. Choose `--interactive <ID>` for manual input or `--stdin-file <ID=PATH>` for a file-based check. To change input modes, stop and generate into a new folder.
