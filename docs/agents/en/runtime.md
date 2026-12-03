# RTC lifecycle batch generation and operation

Part of the mandatory repository instructions linked from [AGENTS.md](../../../AGENTS.md).
Read before generating, editing, or running lifecycle batches. Also read the runtime-setting format rules in [implementation.md](implementation.md) and log/completion rules in [verification.md](verification.md).
All command examples and workspace paths are relative to the repository root unless explicitly stated otherwise.

<a id="shortest-wsl2-rtc-procedure"></a>

## Shortest procedure for RTC-only systems in WSL2

Use this procedure only for user-authorized WSL2 deployments. RTC processes run inside WSL2 and share a Windows-hosted NameService. The approved v2 design must be an acyclic RTC-only graph with matching DataPorts or an approved custom serializer. If the user asks for the detailed procedure, follow [Phase 13](#phase-13-generate-rtc-lifecycle-batch-files) and the [verification guide](verification.md), including applicable setup and recovery checks. Consult the relevant detailed sections if a configuration or blocker falls outside this checklist. Design approval and execution and GUI authorization gates apply in either case.

1. Select the distribution with `wsl -l -v`. Confirm the deployment binaries, Windows rtshell/Python, and CORBA reachability to the shared NameService from both environments. Confirm that Windows can reach the address the WSL RTCs will advertise.
2. Use the [v2 generation command](#v2-wsl-batch-generation) with the confirmed session and the verified deployment bindings. Run `start_rtcs.bat`, `connect_ports.bat`, and `activate_rtcs.bat` in order. Check the receiver's real data against the sender.
3. When stopping is authorized, run `deactivate_rtcs.bat` and `stop_rtcs.bat`. Check that both RTC registrations and owned processes are gone and the shared NameService remains available. Apply the [verification scope](verification.md#verification-scope) when deciding which checks to repeat.

For a compact inventory, run `python3 scripts/preflight_environment.py --wsl-openrtm` inside the target WSL distribution. Use PowerShell to pass a script file to `wsl -d <distro> -e bash <WSL-path>` so Git Bash's argument conversion and nested shell quoting do not rewrite paths. For a CORBA output port on Windows with Python 3.12, use `python scripts/rtprint_compat.py <rtshell-path>:<port>`. This temporarily attaches an observation connector.

After graceful exit and confirmed unregistration, the stop batch may send TERM to the recorded WSL process when PID, start time, and executable match. If the process remains, report it.

## One NameService per machine

Run or reuse one CORBA NameService on each participating machine that runs RTCs. Register each RTC with the NameService on its own machine. For cross-machine connections, resolve each RTC using its own machine's NameService and verify that its advertised RTC IOR is reachable. Configure management tools to query each machine as needed. Use port **2809** by default on each machine.

Reserve TCP **2810** for the OpenRTM master manager. For a standalone RTC with a fixed `corba.endpoints` setting, choose an available port other than the NameService and master manager ports. Use distinct fixed ports for RTC processes listening on the same address.

### Windows and WSL2 on the same machine

From PowerShell, put multiline or quote-sensitive Bash commands in a script and run it with `wsl -d <distro> -e bash <WSL-path>`. If Windows and WSL use the same hostname, use a session-specific naming context and verify the actual registration paths before connecting. Tk or drawstuff GUI processes can outlive `rtexit`. Verify deregistration and owned process exit separately.

For an RTC-only deployment in WSL2, select the distribution with `wsl -l -v`. Check the runtime and rtshell versions, `apt-cache policy openrtm2`, and `DISPLAY` if a GUI is needed. Identify listeners with `Get-NetTCPConnection -LocalPort 2809 -State Listen` on Windows and `ss -ltnp 'sport = :2809'` in WSL. Apply the reachability rules below, then use the five lifecycle batches for the confirmed design. Verify actual data transfer and follow [the verification scope](verification.md#verification-scope) for repeat runs. If rtshell 4.2.10 rejects an approved connection between different IDL types, a dedicated `PortService.connect` helper can be used after checking the live endpoints and serializer.

OpenRTM or ODE built from source can be installed under a dedicated prefix such as `~/rtc-agent-deps/<name>/<revision>` in the target distribution. For new source builds, write a `MANIFEST.txt` at that prefix with the source URL, commit, target OS and architecture, build settings, dependencies, and verification result. When reusing, read the manifest and confirm the expected binaries or libraries are present. If the manifest is missing, verify the provenance once and record it.

For isolated Python serializer checks that use omniORB CDR, initialize the ORB first and set the same endianness as the intended connection.

Use one shared CORBA NameService instance across Windows and all participating WSL2 distributions. Before starting RTCs or a NameService, inspect listeners and service ownership on Windows and in the participating distributions. Reuse the existing instance if both environments can query its root naming context through its advertised IOR. If none is running, start one instance on either Windows or WSL2, using port **2809** by default. Configure all participating RTCs and clients, including rtshell and RTSystemEditor, to use the same shared endpoint. Verify CORBA access from both environments and from any additional host in the approved deployment.

If multiple instances already exist, or the sole instance is reachable only from one environment, identify the owners and affected users and report the conflict. Resolve it through an authorized consolidation or reconfiguration that preserves required registrations and unrelated workloads. A failed reachability check must never trigger a second instance. Keep shared infrastructure running when stopping individual systems.

For Docker deployments using bridge networking, run one dedicated CORBA NameService in each container that runs OpenRTM RTCs. Configure the RTCs in each container to register with their container's instance. Port **2809** can be reused inside each isolated container. If clients connect from outside a container, configure distinct host ports when publishing ports on the same host address, and verify that each NameService and RTC advertises an IOR reachable by the intended clients. The shared Windows/WSL2 rule still applies to native processes and containers using host networking.

When launching an RTC in WSL2, if the user or approved deployment does not explicitly specify its CORBA endpoint address, configure the RTC to publish an IP address reachable from Windows. Resolve a suitable address from the current WSL2 network configuration and verify Windows-to-RTC reachability; do not rely on an automatically selected interface, wildcard, or WSL-local hostname being reachable. Preserve explicitly specified endpoints and report any reachability problem instead of silently replacing them. Apply the detailed endpoint selection and verification rules in [Runtime batches](docs/agents/runtime.md).

If the shared NameService runs in WSL2 and its address is unspecified, publish a WSL2 IP reachable from Windows. If it runs in Windows, publish a Windows address reachable from WSL2. Verify the listening socket and published IOR separately. Preserve explicit endpoint choices and report any reachability conflict. Restart only the verified owning service or process when applying an authorized endpoint change, and preserve its registration data.

For this deployment, restart the NameService only on the first application of the selected endpoint configuration. Record that application in durable non-JSON state; subsequent RTC starts reuse the healthy service without restarting it. Do not reset this state on RTC shutdown or enter an automatic restart loop on a later health-check failure. An endpoint/network change requires a new reviewed configuration application. Preserve registration data and unrelated bindings throughout.

## Phase 13: Generate RTC lifecycle batch files

Prepare RTC DataPort to ROS 2 topic edges with [ROS2Transport preconnections](ros2-transport.md) in the RTC manager configuration. Keep these single-ended connections out of the RTC-to-RTC `rtcon` batches.

After retrieving the final design and preparing the build workspace, generate Windows batch files for operating the RTCs actually instantiated in `build/system/final-session.json`. Include both existing and generated RTCs. Do not include unused templates.

For version 2, select RTCs from `components` using `data.moduleKind == "rtc"` and read settings from `component.data`. Do not launch or activate Hakoniwa assets or ROS 2 nodes as RTCs based on diagram `type: "rtc"`. Run ROS 2 nodes using the [ROS 2 workflow](ros2.md). Classify RTC/Hakoniwa edges by both endpoint module kinds. Mixed and asset-only edges require verified Hakoniwa PDU/transport handling. Report unresolved asset startup or bridge requirements separately.

<a id="v2-wsl-batch-generation"></a>

For an RTC-only WSL2 deployment with the shared Windows NameService, generate the five batches and render the settings and process templates from the confirmed v2 session:

```powershell
python scripts/generate_runtime_batches.py --session build/system/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns 127.0.0.1:2809 --wsl-ns <WindowsIP>:2809 --wsl-ip <WSL_IP> --bind "OPENRTM_CPP_EXAMPLES_DIR=<WSL-examples-directory>"
```

Use the confirmed Deployment Host label, verified endpoints, and one `--bind NAME=VALUE` per required reference. On Windows, make rtshell and its Python CORBA bindings available on PATH. The generator supports acyclic RTC graphs with direct CORBA DataPort connections. For different IDL types, record the approved shared codec in the edge data properties, for example `"properties": {"dataport.marshaling_type": "my_codec"}`. Supply known plugins with `--preload COMPONENT:MODULE` and additional environment with `--env COMPONENT:NAME=VALUE`. A reviewed `-f FILE` in deployment arguments supplies a base configuration. The generated overlay sets naming and shutdown properties and preserves the base preload list when adding plugins. Use the dedicated procedures for service and mixed systems. Use `.\run_rtcs.bat` for combined startup, or run the individual batches in lifecycle order. Pass `--plan` to save a WSL2 batch plan under `logs/`. The process logs are under the output directory's `logs/`.

Place the batch files under:

```text
build/system/scripts/
  start_rtcs.bat
  connect_ports.bat
  activate_rtcs.bat
  deactivate_rtcs.bat
  stop_rtcs.bat
```

Shared settings and native batch subroutines may be added in the same directory when needed. Keep the five operations independently callable. Write the actual runtime commands directly in the `.bat` files; do not make them wrappers around a Python lifecycle controller such as `runtime_control.py`. Python may be used to generate the files, and to run a Python RTC itself.

<a id="windows-native-rtc-deployment"></a>

### Windows-native RTC deployment

[Use the Windows Java deployment procedure for systems with Java RTCs.](#windows-java-rtc-deployment)

[Use the Windows Lua deployment procedure for systems with Lua RTCs.](#windows-lua-rtc-deployment)

[Use the Windows-native shortest procedure for supported configurations.](windows-rtc-shortest.md)

For an explicit Windows target, run the RTC processes as Windows executables or with the installed Windows interpreter. Before building or starting, use Windows PowerShell to check the tools for this deployment:

- Verify `$env:RTM_ROOT` or the actual installation root, its architecture, and the selected sample executable with `Test-Path -LiteralPath $exe` after assigning its verified native path to `$exe`. For catalog C++ samples, use `launch.platforms.windows`. Check Python sample paths and imports with the selected Windows Python.
- For C++ builds, verify MSVC and the Windows SDK in a Visual Studio Developer PowerShell. Use `Get-Command cl, cmake` and `cmake --version`.
- Locate `omniNames.exe` (`Get-Command omniNames.exe` or the installed OpenRTM directory) and confirm the owner of any existing listener with `Get-NetTCPConnection -LocalPort 2809 -State Listen` when using the default port. Verify CORBA reachability with `rtls /localhost:2809/` if the approved endpoint is local, or substitute the approved endpoint. Check `Get-Command rtls, rtcat, rtcon, rtact, rtdeact, rtexit` and the selected interpreter's CORBA bindings.
- Prepare system-specific native batch files using the lifecycle steps in this phase. The WSL2 generators and environment probe apply to WSL2 deployments. `generate_runtime_batches.py --legacy` is tied to a historical configuration. The catalog Windows launch definitions provide executable and argument information for the native scripts.

<a id="windows-java-rtc-deployment"></a>

### Deploy Java RTCs on Windows native

Use the runtime JDK's `java.exe`, classpath, and entry class from [Java RTC generation and build](generation.md#windows-java-rtc-generation). Match the working directory to `rtc.conf` and use the approved host and NameService. If rtshell queries return `CORBA.MARSHAL` for Java RTCs, verify the connections and activation as follows.

Normally use the batches from `generate_runtime_batches.py --platform windows` and rtshell to start, connect and activate RTCs. Leave `-f` out of `arguments`. Pass `--bind "RUNTIME_JAVA_EXE=$java" --bind "OPENRTM_JAVA_CLASSPATH=$classPath"`, plus `OPENRTM_JAVA_EXAMPLES_DIR` for installed samples. Run preflight with `python scripts/preflight_environment.py --windows-rtc-system --java "$builderJava" --runtime-java "$java"`.

Example `deployment` object for a new Java RTC.

```json
{
  "host": "localhost",
  "executable": "${RUNTIME_JAVA_EXE}",
  "workingDirectory": "${WORKSPACE_ROOT}/build/generated/AddOffset",
  "arguments": "-cp \"classes;${OPENRTM_JAVA_CLASSPATH}\" AddOffsetComp",
  "environment": ""
}
```

1. Resolve the named RTC binding. Before saving its IOR, confirm the recorded PID, UTC start time, executable, and ownership of the IIOP listener advertised by the IOR. Treat a CORBA query error separately from binding absence.
2. Use a Java client with the same JDK and OpenRTM Java libraries. Resolve the saved IOR with `ORB.string_to_object` and `RTC.RTObjectHelper.narrow`. Confirm the live port directions, IDL types, and transport. For the approved edge, use `PortService.connect`. A standard same-type CORBA DataPort connection can use `corba_cdr`, `push`, and `flush` when specified by the design. Check `RTC_OK` and verify the same connector on both peers. Reuse equivalent connectors.
3. Activate receivers first with `ExecutionContext.activate_component`. Check the return code and poll for `ACTIVE_STATE` with a deadline. Confirm the actual received data after checking the connectors.

If an absolute `config_file` path with Japanese characters causes `CORBA.DATA_CONVERSION`, set a path **relative to the RTC process working directory**, such as `example.AddOffset0.config_file: ../../windows-java-offset/runtime-config/offset/component.conf`. Verify the resolved file and the loaded settings. Apply this in the local deployment configuration.

Before restarting, confirm the prior RTCs stopped and unregistered and check NameService reachability. Reuse the batches when settings match. To switch from file input to manual input, stop and regenerate into a new directory with `--interactive <ID>`. The generator makes Java `config_file` paths relative.

<a id="windows-dedicated-nameservice"></a>

#### Use a dedicated Windows NameService

Before changing ports, check whether the existing listener can be reused and get approval after explaining that RTSystemEditor must use the new endpoint to see the RTCs. From the generated scripts directory, run `powershell.exe -NoProfile -File .\Manage-WindowsNameService.ps1 -Action Start`, then use `-Action Stop` after verifying RTC shutdown.

If `localhost:2809` is unavailable, identify the existing listener and check CORBA reachability. For an isolated test, use an unused loopback port and a dedicated naming database. Set the listen and published endpoints to the same address. For example, use `omniNames -start 28129 -always -datadir <dedicated-directory> -ORBendPoint giop:tcp:127.0.0.1:28129 -ORBendPointPublish giop:tcp:127.0.0.1:28129`. Set `corba.nameservers`, client lookups, and any batch generator `--nameserver` to `127.0.0.1:28129` in the deployment copy. Query the root naming context over CORBA before launching RTCs.

Stop the RTCs and confirm unregistration first. Stop the dedicated NameService only if this deployment started it and its recorded PID, UTC start time, executable, and owned loopback listener match. Verify that the listener closes. Preserve shared services and listeners owned by any other process.

<a id="windows-lua-rtc-deployment"></a>

### Deploy Lua RTCs on Windows native

Set `data.language` to `Lua`. Use named references for the executable and module paths in the approved design. Implement new Lua RTCs after approval using the [TimedLongLimiter example](../../../examples/lua-rtc-checks/TimedLongLimiter.lua). `generate_session_rtcs.py` generates Python and C++ skeletons.

Use Windows backslashes throughout Lua module paths. Mixed separators can make RTM-Lua resolve the IDL directory incorrectly and report `CosNaming.idl: No such file`. Example deployment object:

```json
{
  "host": "localhost",
  "executable": "${RTM_LUA_DIR}\\bin\\lua.exe",
  "workingDirectory": "${WORKSPACE_ROOT}\\build\\generated\\AddOffset",
  "arguments": "AddOffset.lua",
  "environment": "LUA_PATH=${RTM_LUA_DIR}\\lua\\?.lua;.\\?.lua;;\nLUA_CPATH=${RTM_LUA_DIR}\\clibs\\?.dll;;"
}
```

- After extraction, apply the [RTM-Lua setup and Manager.lua check](install-runtime.md#rtm-lua-installation).
- Run `python scripts/preflight_environment.py --windows-rtc-system --rtm-lua-dir "$luaDir"` to check Lua, RTM-Lua, NameService and rtshell. Add `--sample-exe` for installed C++ samples and `--build-cpp` when building new C++ RTCs.
- Pass `--bind "RTM_LUA_DIR=$luaDir" --rtc-port offset=31042` to Windows batch generation. Replace `offset` with the component ID and assign a different unused port to every Lua RTC. The generator normalizes `LUA_PATH` and `LUA_CPATH` and prepends `-e "io.stdout:setvbuf('no')"` for immediate log output. For manual launches, put that option before the Lua script.

**Verify the registered IOR port.** RTM-Lua 0.5.0 can advertise port 0 when configured with `corba.endpoints: 127.0.0.1:0`, even though the RTC listens on another port. If this occurs, assign an unused fixed port to each affected RTC and put it in the effective configuration, for example `corba.endpoints: 127.0.0.1:31042`. Run the first check before startup and confirm it returns no listener. After startup, use the deployed naming context, instance, and recorded process ID to compare the IOR and the actual listener owned by that PID. Resolve a zero port or a mismatch before connecting or activating the RTC.

These commands use the Windows deployment's generated `check_naming.py`. For manual deployments, use the repository copy at `scripts/templates/wsl-runtime/check_naming.py` with Windows omniORBpy and the OpenRTM Python bindings.

```powershell
$ns = 'localhost:2809'
$context = 'rtcagent_example.cxt'
$instance = 'AddOffset0.rtc'
$port = 31042
Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue

# After startup, use the recorded RTC process ID in $rtcPid.
$binding = python .\check_naming.py $ns --binding-ior $context $instance --ports
if ($LASTEXITCODE -ne 0) { throw 'Cannot read the registered IOR.' }
$advertised = @($binding | Select-Object -Skip 1)
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -OwningProcess $rtcPid -ErrorAction SilentlyContinue)
if ($advertised -notcontains [string]$port -or $advertised -contains '0' -or !$listeners) {
    throw 'Registered IOR and the RTC listener do not match.'
}
```

**If `rtcon` rejects a mixed C++/Lua connection.** Inspect both live port profiles with `rtcat -l <rtc-path>:<port-name>`. Confirm the output-to-input direction, identical IDL types, and support on both ends for `corba_cdr`, `push`, and `flush`. Use `PortService.connect` only for that approved edge after confirming compatibility. The example connects Lua `AddOffset0.out` to C++ `ConsoleOut0.in` using the same `$ns` and `$context` as the IOR check.

Generated `connect_ports.bat` invokes and verifies the checked fallback when `rtcon` fails on a C++/Lua edge. Use the commands below for manual deployment or diagnostics.

```powershell
$properties = Join-Path (Get-Location) 'offset-to-receiver.connector.tsv'
$tab = [char]9
@(
  "dataport.interface_type${tab}corba_cdr"
  "dataport.dataflow_type${tab}push"
  "dataport.subscription_type${tab}flush"
) | Set-Content -LiteralPath $properties -Encoding ascii
$edge = @($context, 'AddOffset0.rtc', 'out', 'ConsoleOut0.rtc', 'in',
          'RTC::TimedLong', 'RTC::TimedLong', $properties)
python .\check_naming.py $ns --connect-standard @edge
if ($LASTEXITCODE -ne 0) { throw 'PortService.connect failed.' }
python .\check_naming.py $ns --connected-standard @edge
if ($LASTEXITCODE -ne 0) { throw 'Connector readback failed.' }
```

Reuse an equivalent live connector. Investigate a conflicting connector instead of adding a duplicate. After readback succeeds, activate the receiver first and verify a received value.

### Resolve runtime commands and settings

- For a Hakoniwa system with a viewer, identify the shared-memory domain and Conductor owner and register the WebSocket bridge before starting simulation. If the running simulation rejects registration, restart the approved composition in order. Check RTC registration, activation and connections, PDU acknowledgments and position changes, and HTTP responses and WebSocket payloads separately.
- Before restarting a GUI component, verify that the previous owned process has exited. After shutdown, verify that owned processes and HTTP/WebSocket listeners have exited, and remove only confirmed stale registrations for the target RTCs from the shared NameService.

- Use one NameService per RTC host and register RTCs with their own host's service. Resolve both ends of cross-machine connections using the corresponding host's naming path.

- Follow the single shared NameService policy in [AGENTS.md](../../../AGENTS.md). Check existing listeners on Windows and in each participating WSL2 distribution before startup. Verify root naming-context calls through the shared endpoint from both environments. If an existing service is unreachable from one side, resolve that service's reachability or report the conflict before starting RTCs.
- With Docker bridge networking, start one dedicated NameService per RTC container and wait for its root naming context before launching the container's RTCs. For external clients, verify the published port and advertised CORBA IORs for both the NameService and RTCs. Use the shared host service policy for host networking.

- **Initial NameService restart only:** this deployment applies the selected endpoint configuration once, restarts the verified NameService service on that initial application, and saves the configuration digest/address in `/var/lib/omniorb/rtc-agent-endpoint.ini`. Later RTC starts verify health and reuse it without restarting. Do not delete the marker on RTC shutdown. A changed endpoint configuration is a separate configuration application; a later health failure or unexpected external configuration change must be reported rather than automatically restarting in a loop. This specific rule takes precedence over the general recovery guidance below for routine startup.

- **WSL2 RTC endpoints:** unless the user or approved deployment explicitly specifies the endpoint address, select an IP address reachable from Windows and configure the RTC's advertised CORBA endpoint accordingly. An unspecified address or a generic automatic/all-interface setting is not an explicitly selected deployment address. Inspect the current WSL2 interfaces and Windows-to-WSL routing, select the appropriate address, and verify it from Windows. Do not hard-code an address from a previous WSL session or select the first address returned by an interface enumeration without checking it.
- Keep the RTC's listen/bind address, advertised IOR address, and NameService address distinct. A wildcard listen address alone does not identify the address Windows clients must use. Use the installed middleware's verified endpoint/publishing configuration syntax; ensure the advertised address/port actually reaches that RTC. NameService connectivity or successful queries from inside WSL2 alone do not prove Windows-to-RTC connectivity.
- For authorized runtime verification, use a Windows-side client to retrieve the RTC through the intended NameService and call the RTC through its advertised IOR; record the selected IP, port, effective configuration and outcome. A TCP probe is a preliminary check, not proof of CORBA reachability. If Windows-side verification is unavailable, report it as unverified rather than claiming Windows access works. Preserve an explicit endpoint and report conflicts or failures. Re-resolve unspecified endpoint addresses when preparing startup after a WSL/network change, and keep generated settings, deployment metadata and the approved session consistent.

- Use NameService port **2809** by default. When the shared service has no explicit address, configure its published IOR with an address of its host that is reachable from both Windows and WSL2. Configure its listen endpoint consistently and verify the installed middleware's publication options. Verify root naming-context calls from both environments and record the actual advertised address and port.
- Reuse an existing NameService without restarting it when it satisfies the required endpoint/publication policy and Windows reachability checks. Probe the naming service itself without dereferencing unrelated RTC registrations: an unreachable registered RTC does not mean the NameService is broken. If it is unhealthy or an unspecified/default publication address is incompatible with Windows access, reconfigure/restart its verified owning service or dedicated owned process, then verify recovery. Preserve registration data and unrelated bindings, including backups before persistence-related repair. Never kill an unidentified listener or silently override an explicit address. Keep a reused/shared NameService running when stopping this system's RTCs. The local root naming-context probe in `scripts/teleop_nameserver.sh` checks local service health only; it must be supplemented by the Windows/publication check for this policy. RTC lifecycle and connection operations still use rtshell directly.
- Some rtshell versions expand the entire naming tree for `rtcat -ll`, even for a specific target, and can time out on unrelated stale RTCs. Keep detailed observation scoped to the intended RTCs. This deployment's read-only `scripts/rtcat_scoped.py` supplies an explicit filtered tree to the installed rtshell formatter. It does not connect, activate, deactivate or exit components; those commands remain directly in the batches.

- Derive executables or interpreters, working directories, arguments, environment variables, hosts, instance names, nameservers, configuration values, and connections from the final design and verified build outputs.
- Generate runtime `rtc.conf` and component configuration files under `build/system/` as needed. Preserve the final design's values and refer to these files from the startup commands rather than modifying existing RTC sources.
- Use the non-JSON runtime-setting formats required by the common implementation rules, including for process-launch/ownership metadata. Generation tools may read the final session JSON, but runtime batches and their process-only helpers must not depend on parsing that JSON or a separate JSON process manifest. Retain a design hash for drift detection.
- Resolve nameserver settings for each tool independently. Do not assume an rtshell path such as `/localhost:2809/...` can be copied unchanged into every OpenRTM runtime setting; verify the installed C++/Python runtime's accepted nameserver syntax.
- Inspect the installed OpenRTM runtime and rtshell utilities, including their help and documented options, before choosing commands. Do not invent command names, flags, CORBA naming paths, or service connector properties. Use native batch commands and rtshell for runtime control, state checks, waiting, and logging. A small PowerShell utility may handle only hidden process launch, PID ownership records, and cleanup of owned processes where native batch commands are insufficient. Do not move lifecycle or connection orchestration into Python, PowerShell, or direct OpenRTM/CORBA API calls.
- Record required tools and dependencies. If an executable, interpreter, naming path, or deployment setting cannot be resolved, identify the missing setting and make the affected operation fail clearly rather than silently skipping the RTC or claiming the batch file is ready.
- For remote hosts, use an established remote execution mechanism or document the per-host launch procedure. Do not treat a remote deployment as a local process.

### Required use of rtshell

Use rtshell for the RTC operations in all four of these batch files:

| Batch file | Operation that must use rtshell |
| --- | --- |
| `connect_ports.bat` | Execute `rtcon` directly to connect RTC DataPorts and ServicePorts. |
| `activate_rtcs.bat` | Execute `rtact` directly to activate RTCs. |
| `deactivate_rtcs.bat` | Execute `rtdeact` directly to deactivate RTCs. |
| `stop_rtcs.bat` | Execute `rtdeact` as needed and `rtexit` directly to request graceful RTC exit. |

Check that rtshell and the required commands are installed and callable in the batch execution environment. Verify their syntax against the installed version's help. If rtshell is unavailable, report it as an unresolved prerequisite and fail the affected operation clearly; do not silently substitute a custom lifecycle/connection implementation. Document rtshell setup and command requirements in `README-runtime.txt`.

Explicit native-endpoint exception: if the installed `rtcon` rejects a single-ended DataPort (as this deployment's rtctree does), use a configuration-driven connection script or verified `manager.components.preconnect` setting for only those native endpoints. The user authorized this exception. Load plugins through rtc.conf, keep endpoint properties in a non-JSON settings file, and keep connection creation outside RTC sources/lifecycle callbacks. The teleop deployment uses `scripts/single_port_connections.py` with `native-connections.ini`, checking existing connectors/properties and rolling back newly created connectors on partial failure. All ordinary RTC-to-RTC connections and lifecycle operations remain direct rtshell commands. Native connection setup occurs in `connect_ports`, before activation; deactivation preserves the connections and exit tears them down.

The command lines for `rtcon`, `rtact`, `rtdeact`, and `rtexit` must appear in their corresponding batch files. Shared `.bat` subroutines may perform repeated readiness/profile checks and polling, but must not conceal these four operations behind another-language controller. rtshell's own Python implementation is compatible with this rule; the restriction is on adding a separate orchestration layer.

### Required behavior of each batch file

1. `start_rtcs.bat`: launch the selected RTCs with their deployment and configuration settings. Reuse a reachable nameserver when available; if a local nameserver must be started, verify its startup command and record ownership. Launch processes without opening extra console windows unless requested. Wait with a bounded timeout until the intended RTC instances are registered and reachable. Record the launched process IDs or equivalent ownership information. Do not connect ports or activate RTCs as part of this operation.
2. `connect_ports.bat`: resolve the actual registered RTCs and connect every edge in the final design. Check DataPort names, directions, and matching data types. For ServicePorts, verify interface names, interface types, and Consumer/Provider polarity, and use the actual IDLs and supported connector properties. Detect equivalent existing connections and avoid duplicates. Verify each requested connection after creation and report failures.
3. `activate_rtcs.bat`: verify the required RTCs and connections are ready, then activate the RTCs in their intended execution contexts. Determine and document an activation order appropriate to the system's data/control dependencies, including feedback loops. Treat an already active RTC as an explicit no-op. Wait for and verify the resulting states; report ERROR states and timeouts.
4. `deactivate_rtcs.bat`: deactivate the selected RTCs in an order appropriate for stopping producers, controllers, and actuators. Treat an already inactive RTC as an explicit no-op. Verify that deactivation completed and report failures.
5. `stop_rtcs.bat`: deactivate active target RTCs as needed, then request graceful RTC exit and wait for completion with a bounded timeout. Verify registration removal and the disposition of the owned process separately. An RTC may unregister while its manager remains alive because automatic shutdown is disabled. Clean up only a verified, dedicated owned manager after graceful exit/RTC removal has been established; compare PID, executable path and start time before fallback termination. Do not terminate unrelated RTCs, shared managers, or nameservers, and do not kill by a broad executable-name match. Leave shared infrastructure running and stop owned infrastructure only when no longer needed. If naming service or process information is unavailable, report the unknown verification result rather than claiming complete shutdown.

### Bounded waits, partial failure, and recovery

- For native simulation cold starts, verify the exact dedicated shared-memory path, ownership and absence of live participants/mappings before retiring stopped-domain files. Archive them with the failed-run evidence; never rotate shared or unidentified domains. Do not apply a destructive reset to a shared NameService or native runtime as a generic retry. Wait for native initialization, running state, PDU allocation and advancing clock/valid telemetry as separate postconditions before enabling control. Record bounded readiness attempts rather than hiding transient failures behind a fixed sleep.

- Configure CORBA call timeouts, registration/transition/exit wait limits, polling intervals, and retry limits in shared settings. Use bounded waits and document effective values. A three-second client timeout proved insufficient during this example's shutdown; ten seconds is a tested recovery value, not a guarantee for every deployment. Distinguish a per-call timeout from the overall operation deadline.
- Treat confirmed naming-service `NotFound`, a live RTC, a stale/zombie reference, `CORBA.TIMEOUT`, and a nameserver/network failure as different results. A failed query is not proof that an RTC has exited. Confirm the naming service is reachable and the intended registration is absent; independently check the recorded process. Do not interpret every nonzero rtshell exit as "already stopped" or "not connected".
- After a timed-out operation, query the actual state before repeating it: the original request may already have completed. Retry only appropriate transient failures, with bounded attempts/backoff. Never blindly repeat activation, connection creation, or exit requests, and do not retry identity/ownership mismatches as though they were communication errors.
- In `stop_rtcs.bat`, a failure for one RTC must not abandon all remaining targets. Continue safe shutdown attempts for independent verified targets in the documented dependency order, respecting actuator/control safety dependencies. Skip unsafe or unverified targets, continue what can safely be completed, and report every unresolved target. Use native batch subroutines/status aggregation rather than a global immediate `goto failed` for each per-RTC error.
- Produce a per-RTC shutdown summary: initial state, deactivation result, exit-request result, registration result, process/manager cleanup result, retries, and remaining/unknown resources. Return nonzero if any required shutdown or verification remains incomplete. If recovery completes all required work, report success together with the recovered failures; do not erase their diagnostic history.

### Batch file quality and verification

- When execution is authorized, verify `start -> start again -> connect -> connect again -> activate -> activate again -> deactivate -> deactivate again -> stop -> stop again -> cold restart`. Compare process identities and connector counts, not just exit codes. Run only the transitions within the authorized scope; preserve unexecuted cases as unverified. A duplicate-prevention option such as `rtcon -d` may return an error for an existing connection; inspect actual behavior. Reuse only a connection whose endpoint objects, ports, types and required properties match on both ends. Reject conflicting or partial connections without silently deleting them. Keep actual `rtcon` calls visible in the batch.

- Use paths based on `%~dp0` and quoted absolute paths so the batch files work when invoked from another working directory or a path containing spaces. Keep shared settings in one place rather than duplicating machine-specific paths across the five files.
- Provide `--plan` for each batch to inspect its intended commands without launching processes or changing registrations, connections or states. Inspect the plan against the final design. Offline generation/plan tests do not establish runtime success.
- Propagate helper failures and return nonzero exit codes for failed operations. Save useful per-operation logs under `build/system/scripts/logs/` without exposing secrets.
- Capture each native command's exit code immediately before another command can overwrite it. Check both that exit code and the requested postcondition. For Windows PowerShell process-only helpers, handle redirected native stderr without treating every warning as a fatal exception; decide native-command failure by the exit code and verification result, while retaining stderr diagnostics.
- Make repeated execution predictable: detect already running instances, existing connections, and completed state transitions. Verify instance identity before reusing a registration; do not start a duplicate or operate on an unrelated RTC with a similar name.
- Provide usage instructions, prerequisites, timeout settings, log locations, and the sequence `start_rtcs.bat` -> `connect_ports.bat` -> `activate_rtcs.bat` -> `deactivate_rtcs.bat` -> `stop_rtcs.bat` in `build/system/scripts/README-runtime.txt`.
- Inspect the generated batch files and helpers against the final design. Generating these files does not itself authorize executing the system or operating hardware. Run lifecycle checks when system execution is within the user's requested scope, and distinguish file generation, build verification, RTC lifecycle verification, and application/hardware behavior verification in the report.
- If an RTC is still a skeleton, state that lifecycle success does not demonstrate its intended processing behavior. Report unexecuted checks and unresolved runtime prerequisites explicitly.

<a id="stop-rtcs-with-a-monitoring-manager"></a>
## Stop RTCs with a monitoring manager

A Python OpenRTM manager that only monitors or controls RTCs in other processes has no locally managed RTCs. With the default automatic shutdown enabled, its ORB can close after about 20 seconds while a direct PDU monitor continues running. A later CORBA call can then fail with `BAD_INV_ORDER (ORBHasShutdown)`.

Set `manager.shutdown_auto: NO` in the monitoring manager's dedicated configuration, or pass `-o manager.shutdown_auto:NO` when starting that manager. On a stop request, keep the monitoring ORB and RTC processes available while performing these steps:

1. Deactivate the target RTCs in the appropriate order and confirm `INACTIVE_STATE` through their execution contexts.
2. Disconnect the system's connectors and confirm that their profiles are removed.
3. Shut down the monitoring manager with `manager.shutdown()` so that its ORB closes after the CORBA operations. Then stop the remaining system-owned processes and verify their exit and the closure of their listeners.

When verifying this configuration, keep the monitor running beyond the configured automatic-shutdown interval before requesting a stop. Confirm deactivation and connector removal from their results and report any cleanup failure separately from process exit.

WSL2 defaults to `ORBnativeCharCodeSet=UTF-8` and sets `PYTHONUNBUFFERED=1` for Python RTCs. Explicit deployment environment values take precedence. In PowerShell, run the generated batches from their directory as `.\start_rtcs.bat` and likewise for the other operations. See [ConsoleIn input and shutdown](openrtm-samples.md#consolein-fifo-shutdown) for FIFO-based RTCs.

<a id="wsl2-java-rtc-deployment"></a>

### Generate and deploy Java RTCs in WSL2

1. Assemble v2 with `make_session.py --platform wsl2 --language Java` and validate it with `validate_session_v2.py`. Prepare the profile JSON with `language.kind: Java` and RTC.xml from the approved design. `generate_session_rtcs.py` covers Python and C++.
2. In WSL2, select JDK 11 or later in Builder's `JAVA_HOME`. Check `"$JAVA_HOME/bin/java" -version`, the OpenRTP plugins and Builder JARs. Run `bash cuirtcbuilder.sh -d "$rtcDir" -f "$rtcXml"`. [Builder setup](generation.md)
3. Follow the [Java RTC toolchain rules](generation.md#java-rtc-toolchain) and verify the selected build JDK, runtime Java, and OpenRTM Java JARs in WSL2. Pass the source files to the selected JDK’s `javac -encoding UTF-8 -cp "$openRtmClassPath" -d classes`. Separate classpath entries with `:`.
4. Use named references for the runtime Java and classpath and pass the real values with `--bind` when generating batches. For installed samples resolve `JAVA_EXECUTABLE`, `OPENRTM_JAVA_CLASSPATH`, and `OPENRTM_JAVA_EXAMPLES_DIR`. Verify [NameService reachability](#wsl2-corba-nameservice-check) from Windows and WSL2.
5. The launcher passes Java component configuration as a path relative to the RTC working directory. If a Japanese path causes a CORBA character conversion error, inspect the relative path and the file it resolves to. Startup reads the registered IOR and checks that the recorded Java process owns the advertised WSL listener. A zero port or ambiguous candidates fail ownership verification. Use the generated batches for connection, activation and shutdown. For Java ConsoleIn using FIFO input, follow the [dedicated process shutdown procedure](openrtm-samples.md#consolein-fifo-shutdown).

<a id="wsl2-lua-rtc-deployment"></a>

### Deploy Lua RTCs in WSL2

1. Assemble the design with `make_session.py --platform wsl2`. For example, to mix existing Python samples with new Lua, set `"language": "Lua"` on the new module in the composition. After approval, follow the [RTM-Lua setup](install-runtime.md#rtm-lua-installation) and check the selected interpreter and `require("openrtm")` inside WSL2. Implement the approved RTC manually using the [Lua example](../../../examples/lua-rtc-checks/TimedLongLimiter.lua). CuiRtcBuilder generation covers Python and C++.
2. Run the [CORBA probes from both environments](#wsl2-corba-nameservice-check). Match `LUA_PATH` and `LUA_CPATH` to the deployment interpreter and check the documented `Manager.lua` fix for explicit endpoints.
3. Assign each Lua RTC a Windows-reachable WSL IP and an unused fixed IIOP port. Exclude ports 2809, 2810, the actual NameService port, and ports assigned to other RTCs. Set `rtcConf.corbaEndpoints` in a deployment copy, for example `172.22.7.26:31042`. After launch, run `python .\check_naming.py $windowsNs --binding-ior $context AddOffset0.rtc --ports` from the generated directory. Substitute the deployed context and instance. Confirm the advertised port against `ss -ltnp 'sport = :31042'` in WSL and the recorded PID. From the generated directory in WSL, `bash ./wsl_rtc_process.sh check offset 31042` also checks the recorded process and its listener. Resolve a zero port or an ownership mismatch before connecting.
4. If `rtcon` rejects a Python/Lua edge, check the live output-to-input direction, matching IDL types, and support for `corba_cdr`, `push`, and `flush`. For the approved edge, set `data.properties` in the deployment copy to `{"dataport.interface_type":"corba_cdr","dataport.dataflow_type":"push","dataport.subscription_type":"flush"}` and regenerate into a separate directory. These properties make the generator use its scoped `PortService.connect` and readback helper for that edge. If already running, stop using the original batches and verify shutdown before switching. For a manual check, use the [connector example](#windows-lua-rtc-deployment) with `--connect-standard` and `--connected-standard`, substituting the deployed endpoint and ports. Activate the receiver first and verify a received value.

For fixed-port Lua RTCs, the generated batches compare the registered IOR with the listener owned by the recorded process. The stop batch disconnects Lua mixed-language edges with explicit connector properties while both peers are still running, before exiting the RTCs.

<a id="wsl2-corba-nameservice-check"></a>

### Verify NameService from Windows and WSL2 over CORBA

The default `--wsl2-rtc-system` preflight queries the root naming context from Windows and WSL2 and compares the returned IORs. A TCP connection to port 2809 can succeed while RTC registration fails because the published endpoint is unreachable. Use Python with omniORBpy and OpenRTM bindings in both environments, adjust the endpoints and distribution, and run the commands from Windows PowerShell at the repository root with WSL using the same checkout.

```powershell
$windowsNs = '172.22.0.1:2809'
$wslNs = $windowsNs
$probe = 'scripts/templates/wsl-runtime/check_naming.py'
$windowsIor = python $probe $windowsNs --probe-root
if ($LASTEXITCODE -ne 0 -or $windowsIor -notmatch '^IOR:') { throw 'Windows CORBA probe failed.' }
$wslIor = wsl -d Ubuntu -e python3 $probe $wslNs --probe-root
if ($LASTEXITCODE -ne 0 -or $wslIor -notmatch '^IOR:') { throw 'WSL2 CORBA probe failed.' }
if ($windowsIor -cne $wslIor) { throw 'NameService root IORs differ.' }
```

If registration fails, inspect the listener and the endpoint published in the IOR separately. Use `Get-NetTCPConnection -State Listen -LocalPort 2809` on Windows to identify the listener owner and check whether both clients can reach the published address. When the existing service cannot be used, an authorized isolated test can start Windows `omniNames` on another free port, such as `12839`, with a dedicated data directory. Choose a Windows IP reachable by both clients, and use options such as `omniNames -start 12839 -always -datadir <dedicated-directory> -ORBendPoint giop:tcp:<WindowsIP>:12839 -ORBendPointPublish giop:tcp:<WindowsIP>:12839`. Generate dedicated batches after both CORBA probes agree. Set `--windows-ns`, `--wsl-ns`, and the deployment `WSL_NAMESERVICE` accordingly. If the design contains a literal endpoint, use a separate deployment copy with the selected endpoint. Stop the test RTCs and confirm unregistration before shutting down the dedicated NameService you started.

### Find WSL2 addresses and bind Python deployment paths

For `${WSL_NAMESERVICE}` in `rtcConf.corbaNameServers`, pass `--bind "WSL_NAMESERVICE=<WSL-client-endpoint>"` with the same endpoint as `--wsl-ns`. The generator checks the resolved value and writes deployment settings while preserving the approved JSON.

Run these commands in Windows PowerShell, replacing Ubuntu with the target distribution:

```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object InterfaceAlias -Like 'vEthernet (WSL*'
wsl -d Ubuntu -e ip -4 route show default
wsl -d Ubuntu -e ip -4 addr show scope global
```

With NAT, compare the Windows WSL adapter IPv4 address with the default gateway reported inside WSL. Use the Windows NameService address reachable from WSL for `--wsl-ns` and confirm that both clients reach the same NameService. For `--wsl-ip`, use the RTC publication address on WSL that Windows can reach. In mirrored mode or other network setups, select addresses using actual reachability.

Typical Python bindings are `--bind "PYTHON_EXECUTABLE=/usr/bin/python3"`, `--bind "OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3"`, and `--bind "WORKSPACE_ROOT=/mnt/c/rtc-work"`. Supply the bindings referenced by the approved design and substitute the actual WSL paths.

Run the generator in Windows PowerShell. If using Git Bash, prefix the command with `MSYS_NO_PATHCONV=1` to keep MSYS from rewriting Linux paths.

The v2 context defaults to `rtcagent_<session-id>.cxt`. For an existing `codex_` deployment, use its original batches or regenerate with `--context-prefix codex`. Keep the same context while the system is running to preserve access to registrations and ownership records.
