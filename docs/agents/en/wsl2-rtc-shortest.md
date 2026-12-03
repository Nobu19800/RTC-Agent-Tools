# Shortest WSL2 RTC design and deployment procedure

Use this only when the user has specified or agreed to WSL2. The RTC processes run **inside WSL2** and use a shared NameService **hosted on Windows**. The system must be RTC-only and acyclic, with matching CORBA DataPorts. New RTCs can use Python or C++. For a Windows-native request, use [Phase 13 for Windows native](runtime.md#windows-native-rtc-deployment).

For Lua RTCs, use [WSL2 Lua deployment](runtime.md#wsl2-lua-rtc-deployment).

For Java RTCs, use [the WSL2 Java procedure](runtime.md#wsl2-java-rtc-deployment).

1. In Windows PowerShell, run `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu --output work/preflight-inventory.json`. Confirm the suggested addresses and paths against the environment, and test CORBA reachability to the shared NameService from Windows and WSL. Check RTC catalog freshness with `python scripts/refresh_rtc_catalog.py` and search both RTC catalogs with `python rtc_search.py <catalog> <query> --brief`.
2. Record the existing and new modules, deployment, ports and edges in v2 JSON. Register with the command below, which validates the proposal and compares API readback. Present the component table with each deployment host and execution platform, and the language-specific Designer link before requesting approval. Apply the file-only fallback and rendering rules in gate 1.
3. Retrieve and validate the approved design. For new RTCs, run `python3 scripts/generate_session_rtcs.py work/final-session.json` in WSL2. Implement the approved behavior and check Python with `py_compile` and a non-starting import using its deployment interpreter. For C++, rebuild the generated CMake project after implementing the behavior. Consult the [generation guide](generation.md) setup section if Builder is unavailable. Preserve reused component sources.
4. Save the authoritative design as `work/final-session.json` and pass deployment values to the generator as shown below. It resolves `${WSL_NAMESERVICE}` in `rtcConf.corbaNameServers` and checks the resolved endpoint against `--wsl-ns`. The generated `rtc.conf` gets the resolved value. Keep the approved JSON unchanged. For ConsoleIn, check [the shutdown mode](openrtm-samples.md#consolein-fifo-shutdown).
5. For a system construction request, start after design approval and successful deployment checks. Run `.\run_rtcs.bat` from the output directory. Confirm registration, connection and actual received values, then leave the system running. Apply AGENTS.md for explicit build-only or no-start instructions and for GUI or hardware authorization. Stop or restart when that is part of the request.

### Registration, readback and deployment examples

Use the public example only for a publishable design. Follow gate 1 in AGENTS.md for local or confidential designs. From Windows PowerShell:

```powershell
$api = 'https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions'
python scripts/validate_session_v2.py work/session-proposal.json --register $api --lang en --unique-id work/registered-proposal.json
```

Registration saves the returned ID in `work/current_session_id.txt`. After approval, fetch the final design from the same API. Include `--compare work/registered-proposal.json` only if the approved design is expected to match the registered proposal. For approved edits, omit comparison and use the retrieved design. The fetch command protects an existing output file from overwrite.

```powershell
python scripts/validate_session_v2.py --fetch --api-base $api --output work/final-session.json --compare work/registered-proposal.json
```

Substitute the confirmed addresses, host and paths in the deployment example below. Pass the bindings referenced by the design.

```powershell
$ns = '172.22.0.1:2809'
python scripts/generate_runtime_batches.py --session work/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns $ns --wsl-ns $ns --wsl-ip 172.22.7.26 --bind "WSL_NAMESERVICE=$ns" --bind 'PYTHON_EXECUTABLE=/usr/bin/python3' --bind 'OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3' --bind 'WORKSPACE_ROOT=/mnt/c/rtc-work'
```

For ordinary runs, collect preflight status, needed versions and deployment values, generator exit codes, warnings, key settings, and receive results. Capture the preflight JSON in a PowerShell variable and inspect fields such as `passed` and `checks[0].detail.recommended`. Read full reports or batch plans only when needed to diagnose a problem. Reuse catalog freshness, sample locations and environment evidence across turns when the design, target and dependency versions still match. Recheck volatile prerequisites such as NameService reachability and the current publication address immediately before startup.

Registration and readback use the same PowerShell HTTP client on Windows. Comparison ignores only `measured` and `selected` on Designer nodes and edges in addition to server timestamps. Positions, ports, connections and settings are still compared.
The stop batch records per-RTC registration and process wait timings in `logs/stop-timing.tsv`. WSL2 Builder uses the default home-directory cache after manifest validation when `CUIRTCBUILDER_LIB_DIR` is unset.


### Assemble and generate RTCs

The [ConsoleIn → AddOffset → ConsoleOut input template](../../../examples/local-designer/python-offset-composition.json) shows sample references, the new Python RTC's ports, configuration and requirements, and the two connections. Python samples use the catalog’s `launch.deployment`; C++ samples use `launch.platforms.linux`. A new Python RTC typically uses `${PYTHON_EXECUTABLE}`, a working directory under `${WORKSPACE_ROOT}/build/generated/<RTC-name>`, and the generated Python file as an argument.

```powershell
python rtc_search.py catalog/openrtm_samples_catalog.json ConsoleIn --language Python --exact --fields launch
python scripts/make_session.py examples/local-designer/python-offset-composition.json work/session-proposal.json
```

After approval, run `python3 scripts/generate_session_rtcs.py work/final-session.json` inside WSL2. It writes new RTC semantic profiles (`basicInfo`, `actions`, `configuration`, `dataPorts`, and `language.kind`), converts them to RTC.xml, and invokes CuiRtcBuilder. Use `--profiles-only` to check profile JSON and XML alone. See the C++ reuse conditions below.

Preflight returns a summary by default. Use `--detail` for the full report. With an IPv4 `--wsl-ns`, `--wsl-ip auto` selects the WSL source address for that route. Verify that Windows can reach it. When passing a path to WSL `--cd`, use an absolute WSL path. From PowerShell, for example, use `wsl -d Ubuntu -e wslpath -a "$((Resolve-Path .).Path)"` to convert the resolved Windows path.

If registration succeeds and readback fails, reuse the reported ID and `work/registered-proposal.json` with `--api-base`. The start batch returns after confirming registration while the RTCs stay running. Read the one-line start, connection and activation summaries for verification counts.

For C++, pass `--language "C++"` to `make_session.py`, or set `"language": "C++"` on individual modules in the composition. Set the new RTC’s deployment executable to `${WORKSPACE_ROOT}/build/generated/<RTC-name>/build/src/<RTC-name>Comp` and pass `--cmake-prefix-path <OpenRTM-prefix>` to generation when needed. Generation builds the C++ skeleton and checks the executable against deployment. Deploy C++ samples using `--bind "OPENRTM_CPP_EXAMPLES_DIR=<WSL-installed-sample-dir>"` when referenced.

If a source-built OpenRTM-aist is installed alongside the system package, set the matching runtime library directory for each affected RTC, for example `--env "offset:LD_LIBRARY_PATH=/home/<user>/rtc-agent-deps/openrtm/lib"`. Use the same OpenRTM build for compiling and launching the RTC.

- `.\status_rtcs.bat` shows the execution state and live connector count for each RTC.
- `.\set_config.bat offset offset 5` sets and verifies the active configuration parameter `offset` for component ID `offset`.

### Combined startup and timings

- `.\run_rtcs.bat` checks the design hash and NameService once, then starts, connects, and activates the RTCs. It retains the same stage-specific checks as the individual batches and stops on the first failure. The individual lifecycle batches remain available. `.\run_rtcs.bat --plan` saves the plan in `logs/run_rtcs.plan.txt`.
- C++ generation records Builder, CMake configure, and overall build times in `<output>/logs/<RTC-name>/timings.json`. With Makefiles or Ninja, `compiler-timings.tsv` lists individual compile and link command times. Their sums can differ from elapsed time when commands run in parallel.
- On a rerun in the same output directory, the generator reuses the project if the profile and Builder dependencies match and preserves implemented source. CMake uses its cache and dependency graph for incremental builds. Use a different output directory when Builder inputs change. To compare Linux storage and `/mnt/c`, use a separate output directory for each and ensure each approved deployment points to its corresponding executable.
- Use `--output` to save the full preflight inventory while retaining the compact standard output. Inspect the referenced build or runtime logs when diagnosing a problem.
