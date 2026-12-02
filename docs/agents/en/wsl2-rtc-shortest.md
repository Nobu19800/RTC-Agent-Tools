# Shortest WSL2 RTC design and deployment procedure

Use this for an acyclic RTC-only system with a shared Windows NameService and matching CORBA DataPorts. Any newly implemented RTCs in this path are Python. For other systems, follow AGENTS.md's applicable guides.

1. In Windows PowerShell, run `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu`. Confirm the suggested addresses and paths against the environment, and test CORBA reachability to the shared NameService from Windows and WSL. Check RTC catalog freshness with `python scripts/refresh_rtc_catalog.py` and search both RTC catalogs with `python rtc_search.py <catalog> <query> --brief`.
2. Record the existing and new modules, deployment, ports and edges in v2 JSON. Run `python scripts/validate_session_v2.py <design.json>` then register under gate 1 in AGENTS.md and compare API readback with `--api-base <session-collection-URL>`. Present the component table and language-specific Designer link before requesting approval. Apply the file-only fallback and rendering rules in gate 1.
3. Retrieve and validate the approved design. For new Python RTCs, run `python3 scripts/generate_session_rtcs.py work/final-session.json` in WSL2. Implement the approved behavior and check with `py_compile` and imports that can be performed without startup using the deployment Python. Consult the [generation guide](generation.md) setup section if Builder is unavailable. Preserve reused component sources.
4. Save the authoritative design as `work/final-session.json` and pass deployment values to the generator as shown below. It resolves `${WSL_NAMESERVICE}` in `rtcConf.corbaNameServers` and checks the resolved endpoint against `--wsl-ns`. The generated `rtc.conf` gets the resolved value. Keep the approved JSON unchanged. For ConsoleIn, check [the shutdown mode](openrtm-samples.md#consolein-fifo-shutdown).
5. For a system construction request, start after design approval and successful deployment checks. Run `.\start_rtcs.bat`, `.\connect_ports.bat`, and `.\activate_rtcs.bat` in order from the output directory. Confirm registration, connection and actual received values, then leave the system running. Apply AGENTS.md for explicit build-only or no-start instructions and for GUI or hardware authorization. Stop or restart when that is part of the request.

### Registration, readback and deployment examples

Use the public example only for a publishable design. Follow gate 1 in AGENTS.md for local or confidential designs. From Windows PowerShell:

```powershell
$api = 'https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions'
python scripts/validate_session_v2.py work/session-proposal.json --register $api --lang en --unique-id work/registered-proposal.json
```

Substitute the confirmed addresses, host and paths in the deployment example below. Pass the bindings referenced by the design.

```powershell
$ns = '172.22.0.1:2809'
python scripts/generate_runtime_batches.py --session work/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns $ns --wsl-ns $ns --wsl-ip 172.22.7.26 --bind "WSL_NAMESERVICE=$ns" --bind 'PYTHON_EXECUTABLE=/usr/bin/python3' --bind 'OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3' --bind 'WORKSPACE_ROOT=/mnt/c/rtc-work'
```

For ordinary runs, collect preflight status, needed versions and deployment values, generator exit codes, warnings, key settings, and receive results. Capture the preflight JSON in a PowerShell variable and inspect fields such as `passed` and `checks[0].detail.recommended`. Read full reports or batch plans only when needed to diagnose a problem. Reuse catalog freshness, sample locations and environment evidence across turns when the design, target and dependency versions still match. Recheck volatile prerequisites such as NameService reachability and the current publication address immediately before startup.

Registration and readback use the same PowerShell HTTP client on Windows. Comparison ignores only `measured` and `selected` on Designer nodes and edges in addition to server timestamps. Positions, ports, connections and settings are still compared.
The stop batch records per-RTC registration and process wait timings in `logs/stop-timing.tsv`. WSL2 Builder uses the default home-directory cache after manifest validation when `CUIRTCBUILDER_LIB_DIR` is unset.


### Assemble a Python sample system

The [ConsoleIn → AddOffset → ConsoleOut input template](../../../examples/local-designer/python-offset-composition.json) shows sample references, the new Python RTC's ports, configuration and requirements, and the two connections. Reused samples take their deployment from the catalog's `launch.deployment`. A new Python RTC typically uses `${PYTHON_EXECUTABLE}`, a working directory under `${WORKSPACE_ROOT}/build/generated/<RTC-name>`, and the generated Python file as an argument.

```powershell
python rtc_search.py catalog/openrtm_samples_catalog.json ConsoleIn --language Python --exact --fields launch
python scripts/make_session.py examples/local-designer/python-offset-composition.json work/session-proposal.json
```

After approval, run `python3 scripts/generate_session_rtcs.py work/final-session.json` inside WSL2. It writes new Python RTC semantic profiles (`basicInfo`, `actions`, `configuration`, `dataPorts`, and `language.kind`), converts them to RTC.xml, and invokes CuiRtcBuilder. Use `--profiles-only` to check profile JSON and XML alone. Use a fresh output directory for generation.

Preflight returns a summary by default. Use `--detail` for the full report. With an IPv4 `--wsl-ns`, `--wsl-ip auto` selects the WSL source address for that route. Verify that Windows can reach it. When passing a path to WSL `--cd`, use an absolute WSL path. From PowerShell, for example, use `wsl -d Ubuntu -e wslpath -a "$((Resolve-Path .).Path)"` to convert the resolved Windows path.

If registration succeeds and readback fails, reuse the reported ID and `work/registered-proposal.json` with `--api-base`. The start batch returns after confirming registration while the RTCs stay running. Read the one-line start, connection and activation summaries for verification counts.
