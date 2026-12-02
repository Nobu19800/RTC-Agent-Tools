# Shortest WSL2 RTC design and deployment procedure

Use this for an acyclic RTC-only system with a shared Windows NameService and matching CORBA DataPorts. Any newly implemented RTCs in this path are Python. For other systems, follow AGENTS.md's applicable guides.

1. In Windows PowerShell, run `python scripts/preflight_environment.py --wsl2-rtc-system --distro Ubuntu`. Confirm the suggested addresses and paths against the environment, and test CORBA reachability to the shared NameService from Windows and WSL. Check RTC catalog freshness with `python scripts/refresh_rtc_catalog.py` and search both RTC catalogs with `python rtc_search.py <catalog> <query> --brief`.
2. Record the existing and new modules, deployment, ports and edges in v2 JSON. Run `python scripts/validate_session_v2.py <design.json>` then register under gate 1 in AGENTS.md and compare API readback with `--api-base <session-collection-URL>`. Present the component table and language-specific Designer link before requesting approval. Apply the file-only fallback and rendering rules in gate 1.
3. Retrieve and validate the final design. For a new RTC, create its semantic profile and run `python3 json_to_rtc_xml.py <profile.json> <RTC.xml>`, then `bash cuirtcbuilder.sh -d <output> -f <RTC.xml>`. Consult the [generation guide](generation.md) setup section if Builder is unavailable. Check the implementation with `python3 -m py_compile <RTC.py>` and an import using the deployment interpreter. If importing would start the RTC, document the checks possible without startup. Preserve reused component sources.
4. Save the authoritative design as `work/final-session.json` and pass deployment values to the generator as shown below. It resolves `${WSL_NAMESERVICE}` in `rtcConf.corbaNameServers` and checks the resolved endpoint against `--wsl-ns`. The generated `rtc.conf` gets the resolved value. Keep the approved JSON unchanged. For ConsoleIn, check [the shutdown mode](openrtm-samples.md#consolein-fifo-shutdown).
5. For a system construction request, start after design approval and successful deployment checks. Run `.\start_rtcs.bat`, `.\connect_ports.bat`, and `.\activate_rtcs.bat` in order from the output directory. Confirm registration, connection and actual received values, then leave the system running. Apply AGENTS.md for explicit build-only or no-start instructions and for GUI or hardware authorization. Stop or restart when that is part of the request.

### Registration, readback and deployment examples

Use the public example only for a publishable design. Follow gate 1 in AGENTS.md for local or confidential designs. From Windows PowerShell:

```powershell
$api = 'https://rt-session-server.rtsystem-designer-web.workers.dev/api/sessions'
python scripts/validate_session_v2.py work/session-proposal.json
if ($LASTEXITCODE -ne 0) { throw 'Proposal validation failed' }
$session = Invoke-RestMethod -Method Post -Uri $api -ContentType 'application/json' -InFile work/session-proposal.json
python scripts/validate_session_v2.py work/session-proposal.json --api-base $api
if ($LASTEXITCODE -ne 0) { throw 'Session readback failed' }
$url = [UriBuilder]::new($session.designerUrl)
$query = [System.Web.HttpUtility]::ParseQueryString($url.Query)
$query['lang'] = 'en'
$url.Query = $query.ToString()
$url.Uri.AbsoluteUri
```

Substitute the confirmed addresses, host and paths in the deployment example below. Pass the bindings referenced by the design.

```powershell
$ns = '172.22.0.1:2809'
python scripts/generate_runtime_batches.py --session work/final-session.json --output build/system/scripts --distro Ubuntu --host WSL2-Ubuntu --windows-ns 127.0.0.1:2809 --wsl-ns $ns --wsl-ip 172.22.7.26 --bind "WSL_NAMESERVICE=$ns" --bind 'PYTHON_EXECUTABLE=/usr/bin/python3' --bind 'OPENRTM_PYTHON_EXAMPLES_DIR=/usr/share/openrtm-2.1/components/python3' --bind 'WORKSPACE_ROOT=/mnt/c/rtc-work'
python scripts/templates/wsl-runtime/check_naming.py 127.0.0.1:2809
wsl -d Ubuntu -e python3 scripts/templates/wsl-runtime/check_naming.py $ns
```

For ordinary runs, collect preflight status, needed versions and deployment values, generator exit codes, warnings, key settings, and receive results. Capture the preflight JSON in a PowerShell variable and inspect fields such as `passed` and `checks[0].detail.recommended`. Read full reports or batch plans only when needed to diagnose a problem. Reuse catalog freshness, sample locations and environment evidence across turns when the design, target and dependency versions still match. Recheck volatile prerequisites such as NameService reachability and the current publication address immediately before startup.
