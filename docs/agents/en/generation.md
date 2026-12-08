# Generated RTC profiles and skeletons

For new Lua RTCs, implement the approved design using the [Lua example](../../../examples/lua-rtc-checks/TimedLongLimiter.lua). CuiRtcBuilder generation in this workflow covers C++ and Python. See [Windows Lua deployment](runtime.md#windows-lua-rtc-deployment) for launch settings.

Part of the mandatory repository instructions linked from [AGENTS.md](../../../AGENTS.md).
Read before exporting profiles, converting RTC.xml, or generating/updating skeletons. Read [implementation.md](implementation.md) before editing implementation files; preserve existing implementation changes.
All command examples and workspace paths are relative to the repository root unless explicitly stated otherwise.

## Phase 11: Handle generated RTCs

Complete the applicable [environment checks](environment.md) first, including a bounded probe of the actual Java executable and required Builder libraries. Preserve failed-tool logs and clean up only verified task-owned hung generator processes.

For each final `components` entry whose `data.moduleKind` is `rtc` and whose source is explicitly classified as `generated`:

1. Create:

```text
build/generated/<RTCName>/
```

2. Use the final `component.data` metadata as the source of truth. Do not generate RTC profiles or skeletons for `moduleKind: "hakoniwa"`, and do not infer generated origin from missing provenance.
3. Read:
   - ports
   - service interfaces
   - configuration
   - deployment
   - implementation.summary
   - implementation.requirements
   - implementation.constraints
   - implementation.notes
4. Generate the RTC definition JSON, RTC.xml, and skeleton code using the procedure below before implementing the RTC. Do this only after the final design has been retrieved and validated.
5. Maintain exact compatibility with connected port types and service interfaces.
6. Do not alter existing RTC interfaces merely to make generated code easier.
7. If an interface is underspecified, stop and report the missing information rather than silently inventing incompatible semantics.

### Generate the RTC definition JSON

For each distinct generated RTC definition instantiated in the final design, write:

```text
build/generated/<RTCName>/<RTCName>.json
```

Use the semantic RTC profile format of the user-provided `rtc_sample.json`, not the RTSystemDesigner session/node format. The following shows its structure; replace the example values, ports, interfaces, and configuration with the final design. Use empty arrays when no configuration, DataPorts, or ServicePorts are needed.

```json
{
  "profileVersion": "0.3",
  "basicInfo": {
    "name": "SampleRTC",
    "description": "Example RT component",
    "version": "1.0.0",
    "vendor": "AIST",
    "category": "example",
    "componentType": "STATIC",
    "activityType": "PERIODIC",
    "componentKind": "DataFlowComponent",
    "maxInstances": 1,
    "executionType": "PeriodicExecutionContext",
    "executionRate": 1000.0
  },
  "actions": {
    "OnInitialize": true,
    "OnActivated": true,
    "OnDeactivated": true,
    "OnExecute": true
  },
  "configuration": [
    {"name": "motor_id", "type": "int", "defaultValue": "0", "widget": "text"}
  ],
  "dataPorts": [
    {"name": "in", "portType": "DataInPort", "type": "RTC::TimedFloat", "position": "LEFT"},
    {"name": "out", "portType": "DataOutPort", "type": "RTC::TimedLong", "position": "RIGHT"}
  ],
  "servicePorts": [
    {"name": "control", "interfaces": [
      {"name": "Controller", "direction": "Provided", "type": "RTC::ControllerService", "instanceName": "controller", "idlFile": "Controller.idl"}
    ]}
  ],
  "language": {"kind": "C++"}
}
```

- Derive component metadata, lifecycle actions, language, configuration names/types/defaults, and port definitions from the final design and its implementation instructions. Do not copy sample-specific values as requirements or silently assume its execution rate or vendor.
- Preserve exact DataPort names, directions, and types. Map input ports to `DataInPort` and output ports to `DataOutPort`.
- Preserve ServicePort and interface names, interface types, instance names, and IDL references. Map Provider to `Provided` and Consumer to `Required` in the JSON interface `direction`.
- Locate the actual IDL files required by service interfaces or custom data types, including their dependencies. Preserve existing interface definitions; create new IDL only when the final design specifies enough information to define it compatibly.
- Keep deployment settings, rtc.conf settings, and the four implementation fields available in the saved final session; do not assume the profile converter carries these into generated code.
- Parse the JSON and compare its ports, configuration, and interfaces against the final design before conversion. If required metadata or interface details are missing, report the missing information rather than inventing them.

### Convert the JSON to RTC.xml

From the repository root, run the repository's converter with its positional input and output arguments:

```powershell
python .\json_to_rtc_xml.py "build/generated/<RTCName>/<RTCName>.json" "build/generated/<RTCName>/RTC.xml"
```

Require a successful exit status, confirm that `RTC.xml` exists and parses as XML, and inspect its component name, language, configuration, DataPorts, and ServicePorts against the JSON. The converter supports a subset of the profile format and does not perform XSD validation; successful conversion alone does not establish interface compatibility. Stop this RTC's generation if conversion or verification fails.

### Generate skeleton code with CuiRtcBuilder

Use `cuirtcbuilder.bat` on Windows or `bash cuirtcbuilder.sh` on Linux and WSL2 with the same options:

- `-d`: output folder.
- `-f`: path to `RTC.xml`.
- `-i`: path to an IDL file required by the RTC.

From the repository root, for an RTC without required IDL files:

```powershell
.\cuirtcbuilder.bat -d "build/generated/<RTCName>" -f "build/generated/<RTCName>/RTC.xml"
```

For an RTC requiring an IDL file:

```powershell
.\cuirtcbuilder.bat -d "build/generated/<RTCName>" -f "build/generated/<RTCName>/RTC.xml" -i "build/generated/<RTCName>/idl/Controller.idl"
```

Replace the example IDL path with the actual file path. Omit `-i` when no IDL is required. If several IDL files are required, inspect the local builder's documented handling of multiple files before invoking it; do not guess a separator or assume repeated `-i` options work.

RTC-Agent-Tools distributes no Builder JARs. Both launchers call the installed OpenRTP generator. The default mode launches `CuiRtcBuilderServiceBridge.java` with JDK 11 or later. Use `--java8` in a JDK 8-only environment. Set `CUIRTCBUILDER_LIB_DIR` to an external directory containing the runtime dependency JARs. The setup script gathers them from the upstream checkout and Maven Central. Report missing prerequisites or generator failures and preserve the JSON and XML for retry. [OpenRTP-aist source](https://github.com/OpenRTM/OpenRTP-aist)

On Windows, install OpenRTP using the OpenRTM-aist MSI. Run the following from the RTC-Agent-Tools root in PowerShell. For service generation, check that `RTM_ROOT` points to the OpenRTM-aist installation. For a custom plugin directory, set `OPENRTP_PLUGIN_DIR`.

```powershell
$deps = Join-Path $env:USERPROFILE 'rtc-agent-deps'
if (!(Test-Path "$deps/OpenRTP-aist/.git")) {
    git clone --depth 1 https://github.com/OpenRTM/OpenRTP-aist.git "$deps/OpenRTP-aist"
}
python scripts/prepare_cuirtcbuilder.py "$deps/OpenRTP-aist" "$deps/cuirtcbuilder-lib"
$env:CUIRTCBUILDER_LIB_DIR = "$deps/cuirtcbuilder-lib"
```

For a Windows C++ RTC with service interfaces, the generated CMake rules run `omniidl` in an ASCII-only temporary directory and return its outputs to the original build directory. If the system temporary directory contains non-ASCII characters, set `RTC_AGENT_TOOLS_IDL_TEMP_DIR` to an existing writable ASCII-only path. For an older generated project, apply the rule before configuring CMake.

```powershell
python scripts/configure_generated_idl.py "build/generated/MyServiceRTC"
cmake -S "build/generated/MyServiceRTC" -B "build/サービス付き RTC" -G "Visual Studio 17 2022" -A x64 "-DOpenRTM_DIR=$env:RTM_ROOT/cmake"
cmake --build "build/サービス付き RTC" --config Release
```

On Ubuntu and WSL2, use the Linux `openrtp2` package. The launcher detects `/usr/lib/<multiarch>/openrtm-<version>/openrtp/plugins` automatically. For a custom installation or when multiple versions are installed, set `OPENRTP_PLUGIN_DIR` to the Linux `plugins` directory. Use `JAVA_HOME` to select the JDK. Keep custom IDL outside the output directory and include the Builder's required creation and update timestamps in RTC.xml. [OpenRTM-aist Linux installation guide](https://openrtm.org/en/doc/installation/install_2_1/install_linux_2_1/install_2_1/)

```bash
export JAVA_HOME=/path/to/jdk-21
export RTM_ROOT=/usr  # Replace with the target OpenRTM development prefix.
deps="$HOME/rtc-agent-deps"
mkdir -p "$deps"
if [[ ! -d "$deps/OpenRTP-aist/.git" ]]; then
    git clone --depth 1 https://github.com/OpenRTM/OpenRTP-aist.git "$deps/OpenRTP-aist"
fi
python3 scripts/prepare_cuirtcbuilder.py "$deps/OpenRTP-aist" "$deps/cuirtcbuilder-lib"
export CUIRTCBUILDER_LIB_DIR="$deps/cuirtcbuilder-lib"
bash cuirtcbuilder.sh -d build/generated/MyRTC -f path/to/RTC.xml
bash cuirtcbuilder.sh -d build/generated/MyServiceRTC -f path/to/ServiceRTC.xml -i path/to/Echo.idl
cmake -S build/generated/MyServiceRTC -B build/generated/MyServiceRTC/build -DCMAKE_BUILD_TYPE=Release
cmake --build build/generated/MyServiceRTC/build
```

The local launcher accepts IDL file paths after `-i` (multiple paths may follow a single `-i`). Its Python wrapper maps these to the containing directories required by the bundled Java library. For ServicePorts, the compatibility bridge restores the IDL source paths that the bundled profile loader otherwise retains only as display values, then delegates generation to the original RTC Builder libraries. Preserve actual upstream IDL contents and dependencies.

For the legacy camera/color/arm example verified in this repository, `scripts/prepare_final_session.py` validates `work/final-session.json`, saves the authoritative snapshot under `build/system/`, and exports semantic profiles for instantiated generated RTCs. This helper expects `nodes` / `rtcTemplates` and is not a version 2 validator/exporter; adapt and verify it before use with `components`. Use `idlSourceDirectory` and `idlIncludeDirectories` in the final generated-RTC metadata to identify the actual service IDLs and their include dependencies. The current myCobot design uses the installed OpenRTM Python SDK's JARA_ARM IDLs, with source paths and SHA256 recorded in the design. The script retains a legacy UR IDL fallback for earlier designs; inspect the resolution before using it for another system. `scripts/generate_final_skeletons.py` verifies the canonical JSON/XML and generates the skeletons with recorded compatibility corrections:

- The bundled builder rejects empty string configuration defaults. Use a separate temporary profile under `work/builder-inputs/` only for generation, then restore the exact authoritative defaults in generated C++ and component configuration. Do not change the saved final session or canonical RTC JSON/XML to hide the limitation.
- Escape quotation marks, backslashes, and other C++ string-literal characters in generated configuration defaults, including the generated test scaffold. Legacy converter fixtures may contain JSON text, but do not introduce JSON-valued runtime defaults in new RTC implementations.
- Remove duplicate IDL entries from the generated CMake input list so shared includes do not create duplicate targets.
- Keep IDL generation inputs outside the output directory to avoid copying a file onto itself.
- Record these corrections and verified source hashes in `skeleton-generation.json`. Refuse to regenerate over edited skeleton sources.

Use `python scripts/test_profile_conversion.py` for converter regression checks. On Windows/MSVC, enable `/utf-8` for Japanese metadata and `/EHsc` for C++ exception handling on every applicable target, while preserving the toolchain's existing flags. Setting `CMAKE_CXX_FLAGS` to `/utf-8` alone can replace required defaults; inspect the effective compiler options and resolve related warnings. A successful skeleton build verifies generated interfaces and compilation only; report behavioral implementation and system execution separately.

Require a successful exit status and verify the expected source/build files were generated with the specified language, component name, ports, configuration, and service interfaces. Do not claim skeleton generation succeeded based only on the existence of the output directory. Do not rerun the builder over implementation changes without checking for overwrites.

Implement the RTC behavior in the generated skeleton using the final implementation instructions. Prefer adding new implementation files and keeping modifications to generated files minimal unless the project's local instructions say otherwise.

The following C++, Python, and Lua implementation rules apply only to newly generated RTCs. Build existing RTCs as obtained from upstream, following Phase 12.
## Windows shell and WSL2 JDK selection

Run generation commands in Windows PowerShell. In Git Bash, prefix commands that pass Linux paths with `MSYS_NO_PATHCONV=1` to disable MSYS argument conversion for that command.

If the default Java is 8, run `ls /usr/lib/jvm` inside the target WSL distribution and select an installed JDK 11 or later. For example, set `export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64`, verify with `"$JAVA_HOME/bin/java" -version`, and run `bash cuirtcbuilder.sh` from the same shell.

The preparation script records the OpenRTP commit, pinned Maven versions, and JAR SHA-256 hashes in `MANIFEST.txt`. A matching cache is reused without downloads. If `JAVA_HOME` is unset and the default Java is older than 11, `cuirtcbuilder.sh` selects an installed JDK under `/usr/lib/jvm`.

<a id="java-rtc-toolchain"></a>

## Choose the Java RTC toolchain

In the deployment environment, check `java -version` and, when compiling, `javac -version`. Identify the actual executables on Windows, Ubuntu, WSL2, or in the Docker container.

- **Java 17 or later is installed.** Reuse the installed JDK or JRE. If compilation is required and only a JRE is installed, use a compatible JDK for compilation. Add `org.jboss.openjdk-orb:openjdk-orb:10.2.0.Final` and `jakarta.transaction:jakarta.transaction-api:2.0.1` to the OpenRTM Java classpath. When generating Java from IDL, use Eclipse `org.glassfish.corba:idlj:4.2.1`. Put the JVM options below before the entry class. Java RTC communication and shutdown were verified with this setup on Windows JDK 26.
- **Java 17 or later is unavailable.** Reuse or install Java 8 with built-in CORBA. Compile with JDK 8 and run with a Java 8 JDK or JRE. On Windows, the JRE 8 bundled with OpenRTM-aist 2.1.0 can run compiled RTCs. On Ubuntu and WSL2, check the target release's official repository for `openjdk-8-jdk` before installing it. Select the build and deployment executables explicitly and retain the system-wide Java default.

```text
-Dorg.omg.CORBA.ORBClass=com.sun.corba.se.impl.orb.ORBImpl
-Dorg.omg.CORBA.ORBSingletonClass=com.sun.corba.se.impl.orb.ORBSingleton
```

Select the Builder and RTC Java runtimes independently. Builder uses JDK 11 or later by default and supports the documented `--java8` mode.

<a id="windows-java-rtc-generation"></a>

## Generate and build Windows-native Java RTCs

Save the composition JSON as UTF-8 and set `$env:PYTHONUTF8 = "1"` in PowerShell if needed. Assemble it with `python scripts/make_session.py <composition.json> work/session-proposal.json --platform windows --language Java` and validate it with `python scripts/validate_session_v2.py work/session-proposal.json`. Prepare the Java profile JSON and RTC.xml from the approved design, then pass the XML to CuiRtcBuilder.

Select the Builder and RTC Java executables using the [Java RTC toolchain rules](#java-rtc-toolchain). Set the example variables for the target and implement the approved behavior before compiling. Use the same Builder Java for preflight `--java` and generation `JAVA_HOME`.

```powershell
$env:JAVA_HOME = $builderJdk
python scripts/run_cuirtcbuilder.py -d $rtcDir -f $rtcXml
if ($LASTEXITCODE -ne 0) { throw 'CuiRtcBuilder failed.' }

$javac = Join-Path $runtimeJdk 'bin\javac.exe'
$java = Join-Path $runtimeJdk 'bin\java.exe'
& $javac -version
& $java -version
$classes = New-Item -ItemType Directory -Force (Join-Path $rtcDir 'classes')
$sources = @(Get-ChildItem -LiteralPath (Join-Path $rtcDir 'src') -Filter '*.java' -Recurse | ForEach-Object FullName)
& $javac -encoding UTF-8 -cp $openRtmClassPath -d $classes.FullName @sources
if ($LASTEXITCODE -ne 0) { throw 'Java RTC build failed.' }
```

Use the absolute `java.exe` path from the selected runtime JDK or compatible JRE for deployment, with the compiled classes and OpenRTM Java dependencies in the classpath. [Windows Java deployment](runtime.md#windows-java-rtc-deployment)

### JDK 8 mode

Prepare Java 8-compatible OpenRTP 2.1.0 plug-ins and the external dependency JARs. Set `JAVA_HOME` to a JDK 8 containing both `java` and `javac`. The launcher compiles the bridge into a temporary directory and removes the class files after generation.

```powershell
.\cuirtcbuilder.bat --java8 -d build/generated/MyRTC -f work/RTC.xml
```

```bash
bash cuirtcbuilder.sh --java8 -d build/generated/MyRTC -f work/RTC.xml
```
