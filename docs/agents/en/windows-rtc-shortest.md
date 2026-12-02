# Shortest Windows-native RTC deployment

Use this for a single Windows host with an acyclic RTC graph, matching standard CORBA DataPorts, installed samples, and any new C++ RTCs.

1. From Visual Studio Developer PowerShell, run `python scripts/preflight_environment.py --windows-rtc-system --sample-exe "$exe" --output work/windows-preflight.json` using the actual sample paths. Repeat `--sample-exe` for each sample. Use `--windows-nameserver <host:port>` when the endpoint differs from `localhost:2809`. Pass `--builder-lib <dependency-directory>` when needed. Prepare the shared NameService first if needed. Use the [generation guide](generation.md) for version and hash validation of the dependency cache.
2. Adapt the [composition example](../../../examples/local-designer/python-offset-composition.json) for Windows paths and the intended host, ports, and connections. Run `python scripts/make_session.py <composition.json> work/session-proposal.json --platform windows --language "C++"`. Follow the AGENTS.md gates for registration, readback, link presentation and approval. Use the permitted network route from the first Designer request when restrictions are known.
3. Fetch the approved design. Run `python scripts/generate_session_rtcs.py work/final-session.json` to produce and build the C++ skeleton. Use `${WORKSPACE_ROOT}/build/generated/<name>/build/src/Release/<name>Comp.exe` in deployment. If CMake cannot locate the OpenRTM SDK, pass `--cmake-prefix-path <SDK-path>`. Implement the approved behavior and rebuild.
4. Run `python scripts/generate_runtime_batches.py --platform windows --session work/final-session.json --output build/windows-system --host localhost --bind "OPENRTM_CPP_EXAMPLES_DIR=$sampleDir" --dll-dir "$rtmBin"`. Use the approved host label and actual Windows paths. Add `--interactive <ID>` when a visible input console is requested.
5. In `build/windows-system/scripts`, run `.\start_rtcs.bat`, `.\connect_ports.bat`, and `.\activate_rtcs.bat` in order. To stop, run `.\stop_rtcs.bat` directly while ConsoleIn is waiting for input.

Startup records PID, start time, executable and IOR. Stop first attempts normal shutdown with a deadline. If ConsoleIn remains registered, verify ownership before terminating the dedicated process and remove only a matching stale IOR. Stop continues with the remaining RTCs and records results and timings in `logs/`. For other configurations, use [Phase 13](runtime.md#windows-native-rtc-deployment).

## Troubleshooting references

- Review `recommendedJavaHome` and `builderLibrary` in preflight for supported JDK installations, missing JARs, and cache verification. Set `JAVA_HOME` to the chosen JDK in Developer PowerShell.
- In `timings.json`, `builder_input_check` measures dependency and profile checks separately from Builder generation. Windows reuses cached JAR checksums when file metadata matches. The first run or a changed JAR reads the archive contents. Pass `--rehash-builder-inputs` for a full recheck.
- For hand-written batches, inspect `Connected to  <peer-port>` with `rtcat -ll`. Write C++ `rtc.conf` and component configuration using the Windows ANSI code page (`mbcs`). Use `ping -n 2 127.0.0.1 >nul` for a retry delay in a batch without stdin.
- Use the generated stop batch for a blocked ConsoleIn. Remove stale bindings only when their IOR matches the saved record. For received values see [Windows file input verification](openrtm-samples.md#windows-consolein-file-input).
